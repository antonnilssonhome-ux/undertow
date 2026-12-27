"""Audit the assembled Z80 paths, score and chapter restores in a built ROM.

python demo/music/check.py out/undertow-music

The verifier consumes the cart and symbol map. It doesn't import the composer.
"""

import argparse
from pathlib import Path
import struct


TICKS = 128 * 96
CHAPTER = 4 * 96


def paths(code):
    """Follow both outcomes of every conditional JP in the sample loop.

    All conditional jumps here are absolute, so both outcomes cost ten T-states.
    Record the end of the instruction writing each YM address or data byte.
    """
    operations = {}
    for length, clocks, hexbytes in (
        (1, 4, "00 07 0c 4f 57 5f 67 6f 81 9f af b7 d9"),
        (1, 6, "13 23"),
        (1, 7, "02 0a 1a 7e"),
        (2, 7, "06 0e 3e e6 ee fe"),
        (2, 8, "cb"),
        (3, 10, "11 c2 c3 ca d2 e2"),
        (3, 13, "32 3a"),
    ):
        for opcode in bytes.fromhex(hexbytes):
            operations[opcode] = length, clocks
    origin = code.index(bytes.fromhex("1a b7 ca"))
    queue = [(origin, 0, ())]
    completed = []
    while queue:
        pc, cycles, bus = queue.pop()
        if pc == origin and cycles:
            completed.append((cycles, bus))
            continue
        assert origin <= pc < 0xdc and cycles < 300, (pc, cycles)
        op = code[pc]
        size, elapsed = operations[op]
        cycles += elapsed
        if op == 0xcb:
            assert code[pc+1] == 0x67  # BIT 4,A
        if op == 0x02:                 # LD (BC),A
            bus += (cycles,)
        if op in (0x32, 0x3a):
            addr = int.from_bytes(code[pc+1:pc+3], "little")
            assert addr in (0xde, 0x4000, 0x4001)
            if op == 0x32 and addr != 0xde:
                bus += (cycles,)
        if op in (0xc2, 0xc3, 0xca, 0xd2, 0xe2):
            queue.append((int.from_bytes(code[pc+1:pc+3], "little"), cycles, bus))
        if op != 0xc3:
            queue.append((pc + size, cycles, bus))
    assert len(completed) == 40
    assert set(completed) == {(264, (123,)), (264, (123, 184, 214, 254))}, set(completed)
    print(f"Z80: {len(completed)} branch paths at 264 T-states. DAC at 123, FM data at 214.")


def packet(rom, pointer):
    header = rom[pointer]
    pointer += 1
    n, m = header >> 4, header & 15
    if n == 15:
        n = rom[pointer]
        pointer += 1
        assert n >= 15
    end = pointer + n*2
    return list(struct.iter_unpack("BB", rom[pointer:end])), rom[end:end+m], end+m


class Chips:
    def __init__(self):
        self.fm = {}
        self.keys = dict.fromkeys((0, 1, 2, 4, 5), 0)
        self.tone = [1023, 1023, 1023, 4]
        self.volume = [15, 15, 15, 15]

    def write(self, code, pairs, tones):
        drums = {}
        latch = None
        for op, value in pairs:
            if op == 0xfe:
                lane = value & 16
                assert 0xe0 <= value <= 0xfe and value % 2 == 0 and lane not in drums
                drums[lane] = value
                continue
            reg, port = code[0x100 + op], op & 1
            assert op < 0xfe and reg != 0
            if reg < 0x30:
                assert not port and reg in (0x22, 0x27, 0x28)
                if reg == 0x28:
                    voice = value & 7
                    assert voice in self.keys
                    self.keys[voice] = value & 0xf0
                    continue
                if reg == 0x27:
                    assert value in (0, 0x40)
            else:
                assert reg <= 0xb6 and reg & 3 != 3
                assert not (port and reg & 3 == 2), "channel six reserved for DAC"
            if 0xa0 <= reg < 0xb0:
                if reg & 4:
                    assert latch is None
                    latch = (port, reg-4)
                else:
                    assert latch == (port, reg), "frequency write without matching high byte"
                    latch = None
            self.fm[port, reg] = value
        assert latch is None
        low = None
        for b in tones:
            if b & 128:
                ch = (b >> 5) & 3
                if b & 16:
                    self.volume[ch] = b & 15
                elif ch == 3:
                    self.tone[ch] = b & 7
                else:
                    assert low is None
                    low = (ch, b & 15)
            else:
                assert low is not None and b < 64
                self.tone[low[0]] = (b<<4) | low[1]
                low = None
        assert low is None
        return drums


def samples(rom, syms, code):
    ptr = syms["percussion"]
    tails = set()
    for cmd in (0xe0, 0xe2, 0xe4, 0xe6, 0xee, 0xf0, 0xf2, 0xf4, 0xf6, 0xf8, 0xfe):
        addr = struct.unpack_from("<H", code, cmd)[0]
        if cmd in (0xee, 0xfe):
            assert addr == 0xdc and code[addr] == 0
            continue
        assert 0x600 <= addr < 8192
        zero = rom.index(0, ptr+addr-0x600, ptr+8192-0x600)
        assert zero > ptr+addr-0x600
        tails.add(zero-ptr+1)
    assert len(tails) == 4
    print(f"Drums: {max(tails):,} bytes in four samples, {8192-0x600-max(tails)} Z80 bytes spare.")


def verify(folder):
    rom = (folder/"Undertow.md").read_bytes()
    syms = {row[2]: int(row[0], 16) for line in (folder/"symbol.txt").read_text().splitlines()
            if len(row := line.split()) == 3}
    code = rom[syms["tide"]:syms["tide"]+512]
    assert code[0xdc:0xe0] == b"\0\xff\0\0"
    paths(code)
    samples(rom, syms, code)
    position = start = syms["score_bytes"]
    key = syms["keyframes"]
    timeline = Chips()
    sizes, jumps = [], []
    for t in range(TICKS):
        pairs, tones, position = packet(rom, position)
        sizes.append(len(pairs))
        triggers = timeline.write(code, pairs, tones)
        if "echo_page" in syms:
            page = rom[syms["echo_page"]+t//8]
            i = rom[syms["echo_index"]+page*8+t%8]
            pair = struct.unpack_from(">H", rom, syms["echo_state"]+i*2)[0]
            assert (pair>>4, pair&15) == (timeline.tone[1], timeline.volume[1]), t
        if t % CHAPTER:
            continue
        i = t//CHAPTER
        adr = struct.unpack_from(">H", rom, syms["key_index"]+i*2)[0]
        resume = struct.unpack_from(">I", rom, syms["after_key"]+i*4)[0]
        assert resume == position-start and key == syms["keyframes"]+adr
        fm, psg, key = packet(rom, key)
        jumps.append(len(fm))
        restored = Chips()
        actual = restored.write(code, fm, psg)
        assert actual == {0: triggers.get(0, 0xee), 16: triggers.get(16, 0xfe)}
        assert vars(restored) == vars(timeline), f"chapter restore diverges at tick {t}"
    assert not pairs and not tones, "PAL wrap needs an empty last tick"
    print(f"Score: {position-start:,} bytes, {TICKS:,} ticks, {len(jumps)} matching chapter restores.")
    if "hand_chart" in syms:
        p = syms["hand_chart"]
        for i in range(TICKS//12):
            m, up, down, both = rom[p+i*4:p+i*4+4]
            assert m == both and 0 < (down&31) < (m&31) < (up&31), i
        print(f"Live part: {TICKS:,} echo restores and {TICKS//12:,} ordered voicings.")
    # One FM pair per sample. Reserve a slot for noticing the mailbox
    # and one for the unknown phase of the Z80 when the 68000 lets go.
    pal_pairs = (sizes[t]+sizes[t+1] for t in range(5, TICKS-1, 6))
    for label, peak, rate, hz in (
        ("NTSC", max(sizes), 3579545, 59.922743),
        ("PAL", max(max(sizes), max(pal_pairs)), 3546894, 49.701459),
        ("Seek", max(jumps), 3579545, 59.922743),
    ):
        assert 2*peak+1 <= 512
        stall_ms = 1000*(1/hz - (peak+2)*264/rate)
        assert stall_ms > 0
        print(f"{label}: peak {peak} FM pairs, {stall_ms:.2f} ms left for bus holds and IRQ variation.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    verify(parser.parse_args().folder)
