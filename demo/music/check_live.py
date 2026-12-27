"""Verify the PSG registers on every field of the show or music-only ROM.

Build from the beginning with music enabled. The bundled PicoDrive core includes
the eight PSG registers in its save state. Find the bank by the opening
chord so the check does not need a hard-coded offset into a particular build.
"""
import argparse
import ctypes
import json
from pathlib import Path
import struct
import sys

from check import Chips, packet, TICKS
import lead

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from capture import open_core, pad_button


def original(rom, symbols):
    p = symbols['score_bytes']
    code = rom[symbols['tide']:symbols['tide']+512]
    chips = Chips()
    for _ in range(TICKS):
        pairs, tones, p = packet(rom, p)
        chips.write(code, pairs, tones)
        yield [v for reg in zip(chips.tone, chips.volume) for v in reg], tones


def partial_match(previous, actual, packets):
    """Some long transfers leave the core partway through the sound IRQ.
    Accept only a state reachable by an ordered prefix of this field's
    individual PSG writes. Do not ignore a late sample or use loose delays.
    """
    if previous == actual:
        return True
    r = previous.copy()
    for data in packets:
        for value in data:
            if value & 128:
                reg = (value >> 4) & 7
                if reg == 6:
                    r[reg] = value & 7
                elif reg & 1:
                    r[reg] = value & 15
                else:
                    r[reg] = (r[reg] & ~15) + (value & 15)
            else:
                r[reg] = (r[reg] & 15) + (value << 4)
            if r == actual:
                return True
    return False


def pattern(i):
    # Drift across the grid, varying both the held pitch and the instant of
    # release. Hit the key again during a tail as well as after a long rest.
    i %= 173
    if i < 13 or 19 <= i < 42 or 116 <= i < 141 or 142 <= i < 147 or i >= 152:
        return []
    if i < 18 or 99 <= i < 111:
        return ['B', 'Up']
    if i == 18 or 111 <= i < 116 or 147 <= i < 152:
        return ['B', 'Down']
    return ['B']


def performance(i, length):
    """Record, latch, overdub, clear and relatch a partly filled phrase."""
    phrase, n = divmod(i, length)
    if phrase == 63:
        # Enter the wrap playing Up. The tape must carry that fingering
        # into the next minor chord with no physical key held at tick 0.
        if n < 24 or n >= length-16:
            return ['B', 'Up']
        return ['Start', 'Up'] if n == 24 else []
    if phrase == 64:
        return ['Start', 'Down'] if n == 24 else []
    phase = phrase % 7
    if phase == 0:
        return pattern(i)
    if phase == 1:
        # A held Start changes direction after its rising edge.
        return {3: ['Start', 'Up'], 4: ['Start', 'Down']}.get(n, ['Down'])
    if phase == 2:
        return ['B', 'Up'] if n%24 < 12 else []
    if phase == 3:
        return ['B', 'Down'] if n%36 < 8 else ['Up']
    if phase == 4:
        return []
    if phase == 5:
        if n == 16:
            return ['Start', 'Down']
        if n == 33:
            return ['Start', 'Up']
        return ['B'] if 21 <= n < 28 else []
    return ['Start', 'Down'] if n == length-2 else []


def verify(folder, pal=False, idle=False, looper=False):
    rom = (folder/'Undertow.md').read_bytes()
    symbols = {row[2]: int(row[0], 16) for line in (folder/'symbol.txt').read_text().splitlines()
               if len(row := line.split()) == 3}
    stream = list(original(rom, symbols))
    chart = lead.chart()
    tones, levels = lead.shades()
    key = age = played = restores = audible = 0
    previous, parts = None, 0
    recording = [0]*(160 if pal else 192)
    latched = start = False
    replayed = overdubbed = clears = 0
    prefix = 'PAL' if pal else 'NTSC'
    frames = TICKS*5//6 if pal else TICKS
    show = len(json.loads((folder/'program.json').read_text())) > 1
    _, loop, _ = packet(rom, symbols['keyframes'])
    # Cross the natural wrap on the continuous build.
    if show:
        frames += 80 if pal else 96
    e = open_core(folder, 'picodrive', pal)
    try:
        size = e.core.retro_serialize_size()
        state = ctypes.create_string_buffer(size)
        offset = None
        i = 0
        for _ in range(frames+16):
            pad = performance(i, len(recording)) if looper else [] if idle else pattern(i)
            e.hold([pad_button('picodrive', x) for x in pad])
            e.step()
            if i == 0 and not e.get('on_screen'):
                continue
            tick = (i + i//5 if pal else i) % TICKS
            assert e.get('music_due') == tick+1, (i, tick, 'Use the full show or --only music')
            assert not (e.get('missed') or e.get('fault') or e.get('errors')), i
            expected = stream[tick][0].copy()
            if not tick:
                key = 0
            pos = 1 if 'Up' in pad else 2 if 'Down' in pad else 0
            gesture = 32 | pos if 'B' in pad else 0
            if looper:
                edge = 'Start' in pad and not start
                start = 'Start' in pad
                if edge and pos:
                    latched = pos == 1
                    if not latched:
                        recording = [0]*len(recording)
                        clears += 1
                j = i%len(recording)
                if gesture or not latched:
                    recording[j] = gesture
                    overdubbed += latched
                else:
                    gesture = recording[j]
                    replayed += int(bool(gesture))
                assert e.get('riff_on') == latched and e.get('lead_input') == gesture, (i, pad, gesture)
            took_over = key or gesture
            if gesture:
                new = chart[4*(tick//12)+(gesture & 3)]
                if key != new or age >= 48:
                    age = 0
                else:
                    age = age+1 if age < 47 else 24
                key = new
                played += 1
            elif key:
                age = max(age+1, 48)
                if age == 64:
                    key = 0
                    restores += 1
                    audible += expected[3] < 15
            if key:
                p = (key%32*64+age)*2
                expected[2] = tones[p]%16 + tones[p+1]*16
                expected[3] = levels[key//32*64+age]%16
            if not e.core.retro_serialize(state, size):
                raise RuntimeError("PicoDrive save failed")
            if offset is None:
                signature = struct.pack('<8I', *expected)
                assert state.raw.count(signature) == 1, 'Expected one PSG bank in the core state'
                offset = state.raw.index(signature)
            regs = list(struct.unpack_from('<8I', state, offset))
            if regs != expected:
                writes = [stream[tick][1] if tick else loop]
                if pal and tick and i%5 == 0:
                    writes.insert(0, stream[tick-1][1])
                if took_over:
                    divider = expected[2]
                    writes.append([0xa0 | (divider & 15), divider >> 4, 0xb0 | expected[3]])
                assert (show and e.get('song') == tick and previous is not None
                        and partial_match(previous, regs, writes)), (i, tick, pad, key, age, regs, expected)
                parts += 1
            previous = expected
            i += 1
            if i == frames:
                break
        assert i == frames
    finally:
        e.quit()
        e.session.cleanup()
    assert idle or (played and restores and audible)
    print(f"{prefix} PSG matched all eight registers on {frames:,} fields "
          f"({parts} sampled partway through a packet). "
          f"The live key played for {played:,} fields. "
          f"Of {restores} restores, {audible} resumed a sounding echo.")
    if looper:
        assert replayed and overdubbed and clears
        print(f"Two-bar loop replayed {replayed:,} sounding fields, "
              f"overdubbed {overdubbed:,} fields and cleared {clears} times.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--pal', action='store_true')
    controls = parser.add_mutually_exclusive_group()
    controls.add_argument('--idle', action='store_true', help='leave the controller untouched')
    controls.add_argument('--loop', action='store_true', help='latch, overdub and clear two-bar recordings')
    args = parser.parse_args()
    verify(args.folder.resolve(), args.pal, args.idle, args.loop)
