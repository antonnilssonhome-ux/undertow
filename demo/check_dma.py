"""Verify UNDERTOW's cartridge header and the actual DMA queues in Genesis Plus GX.

Run python -B demo/check_dma.py out/undertow --setup and repeat with --pal.
The first pass observes the original ROM. The optional second pass records
display-off transfers in a disposable copy using the existing SGDK assembler.
It preserves every linked address and adds no code to the distributed binary.
The observer costs cycles, so use capture.py on the original for timings.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

import numpy as np

import build
import capture


# Batch in engine.c has 19 words of metadata, two long pointers and 48 packets.
HEADER_WORDS = 23
MAX_PACKETS = 48
PACKET_WORDS = 8
BATCH_WORDS = HEADER_WORDS + MAX_PACKETS * PACKET_WORDS
MODES = {(1, 0x80): ("VRAM", 65536), (1, 0x90): ("VSRAM", 80), (3, 0x80): ("CRAM", 128)}
TRACE_BASE = 0xffffe000
TRACE_COUNT = 64


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def checksum(image):
    return int(np.frombuffer(image, dtype=">u2", offset=512).sum(dtype=np.uint64)) & 65535


def check_image(image, syms):
    require(len(image) <= 0x400000 and len(image) % 65536 == 0, "Invalid ROM length")
    require(image[0x100:0x104] == b"SEGA" and image[0x1f0:0x1f3] == b"JUE", "Header identity")
    limits = struct.unpack_from(">4I", image, 0x1a0)
    require(limits == (0, len(image)-1, 0xff0000, 0xffffff), "Header memory ranges")
    require(checksum(image) == struct.unpack_from(">H", image, 0x18e)[0], "Checksum mismatch")
    used = syms["_init_src"] + syms["_init_end"] - syms["_init_start"]
    require(512 <= used <= len(image) and image[used:] == b"\xff"*(len(image)-used), "ROM padding")
    vectors = struct.unpack_from(">64I", image)
    require(vectors[:2] == (0x1000000, syms["reset"]), "Initial stack or reset vector")
    require(vectors[28] == syms["hint_vector"] and vectors[30] == syms["vblank"], "IRQ vectors")
    for i, addr in enumerate(vectors[1:], 1):
        if i != 28:
            require(512 <= addr < used and addr % 2 == 0, f"Bad vector {i}")
    space = syms["fault"] - syms["hint_vector"]
    for name in ("gates", "ink"):
        if name+"_start" in syms:
            size = syms[name+"_end"] - syms[name+"_start"]
            require(0 < size <= space, f"{name} handler exceeds the RAM vector")
    require(syms["_bss_end"] <= 0xfffff000, "Stack reserve")
    print(f"Cartridge {len(image):,} bytes, used {used:,}, checksum {checksum(image):04X}")
    return used


def decode(words, previous, used, stats):
    step, hi, lo, c, b, a, command, tail = words
    require([w >> 8 for w in words[:6]] == [0x8f, 0x94, 0x93, 0x97, 0x96, 0x95], "Register order")
    require(c < 0x9780, "Unexpected DMA fill or copy")
    step &= 255
    size = ((lo & 255) | ((hi & 255) << 8)) * 2
    src = ((a & 255) | ((b & 255) << 8) | ((c & 127) << 16)) * 2
    dst = (command & 0x3fff) | ((tail & 3) << 14)
    key = (command >> 14, tail & 0xfffc)
    require(key in MODES, f"Invalid command {command:04X} {tail:04X}")
    mode, limit = MODES[key]
    require(size and step and not ((dst | step) & 1), "Empty or unaligned transfer")
    require(src+size <= used or 0xff0000 <= src < src+size <= 0x1000000, f"Source {src:06X}+{size}")
    require(src >> 17 == (src+size-1) >> 17, f"128 KiB wrap at {src:06X}+{size}")
    require(dst + (size//2-1)*step + 2 <= limit, f"{mode} wrap at {dst:04X}, step {step}")
    if previous and src & 0x1ffff == 0 and previous[0] == src:
        require(previous[1:] == (mode, step, dst), f"Discontinuous split at {src:06X}")
        stats["splits"] += 1
    stats[mode] += 1
    stats["packets"] += 1
    stats["bytes"] += size
    return src+size, mode, step, dst+size//2*step


def setup_probe(dest, image, syms, used):
    # insert a jump at the first LEA in send_dma. A0 points to the
    # caller's packet. A1 and D1 are scratch per the 68000 C ABI.
    require(syms["_bss_end"] <= TRACE_BASE, "Trace ring overlaps BSS")
    patch = syms["send_dma"]+8
    require(image[patch:patch+6] == bytes.fromhex("43f9 00c0 0004"), "Check send_dma layout")
    asm = dest/"trace.s"
    asm.write_text(f"""
        .text
        tst.w 0x{syms['setup']:x}
        beq.s 2f
        move.w 0x{TRACE_BASE:x},d1
        andi.w #{TRACE_COUNT-1},d1
        lsl.w #4,d1
        lea 0x{TRACE_BASE+2:x},a1
        adda.w d1,a1
        .rept 4
        move.l (a0)+,(a1)+
        .endr
        lea -16(a0),a0
        addq.w #1,0x{TRACE_BASE:x}
2:      lea 0xc00004,a1
        jmp 0x{patch+6:x}
""")
    obj = dest/"trace.o"
    raw = dest/"trace.bin"
    subprocess.run([build.BIN/"as.exe", "-m68000", "--register-prefix-optional", "-o", obj, asm], check=True)
    subprocess.run([build.BIN/"objcopy.exe", "-O", "binary", obj, raw], check=True)
    body = raw.read_bytes()
    require(used+len(body) <= len(image), "Trace code needs free ROM padding")
    copy = bytearray(image)
    copy[patch:patch+6] = struct.pack(">HI", 0x4ef9, used)
    copy[used:used+len(body)] = body
    struct.pack_into(">H", copy, 0x18e, checksum(copy))
    (dest/"Undertow.md").write_bytes(copy)


def inspect(folder, used, pal, probe):
    e = capture.open_core(folder, pal=pal)
    ram = e._words
    base = e.syms["lists"]//2
    stats = Counter()
    seen = 0
    expected = None
    previous = None
    startup = 0
    try:
        # Include the startup transfers, the whole score and the first reveal after wrap.
        for frame in range((10240 if pal else 12288) + 32):
            require(not (e.get("errors") or e.get("fault")), "Engine error")
            if probe:
                ptr = (TRACE_BASE & 65535)//2
                count = int(ram[ptr])
                require(seen <= count <= seen+TRACE_COUNT, "Trace ring overrun")
                for i in range(seen, count):
                    start = ptr + 1 + (i % TRACE_COUNT)*PACKET_WORDS
                    previous = decode(ram[start:start+PACKET_WORDS].tolist(), previous, used, stats)
                seen = count
            else:
                if expected is not None:
                    require(expected == e.get("last_bytes"), "Queue did not match the next flush")
                expected = 0
                pending = e.get("pending")
                if pending:
                    require(pending in (1, 2) and e.get("writing") != pending-1, "Queue ownership")
                    q = base + (pending-1)*BATCH_WORDS
                    count, size, _, _, nregs = ram[q:q+5].tolist()
                    require(count <= MAX_PACKETS and nregs <= 16, "Batch overflow")
                    require(all(0x8000 <= r < 0x9800 for r in ram[q+5:q+5+nregs]), "Bad register")
                    delay = (e.get("deadline") - e.frame()) & 65535
                    if delay <= 1 or delay >= 32768:
                        expected = size
                        stats["max_dma"] = max(stats["max_dma"], size)
                        stats["max_packets"] = max(stats["max_packets"], count)
                        stats["max_regs"] = max(stats["max_regs"], nregs)
                        start = q+HEADER_WORDS
                        before = stats["bytes"]
                        previous = None
                        for i in range(count):
                            pos = start + i*PACKET_WORDS
                            previous = decode(ram[pos:pos+PACKET_WORDS].tolist(), previous, used, stats)
                        require(stats["bytes"]-before == size, "Batch byte total")
            if not e.get("presents"):
                startup += 1
                require(startup < 32, "Display never started")
            e.step()
        require(stats["packets"] > 0, "No packets observed")
        print("Setup probe" if probe else "Original queues", dict(stats))
        return dict(stats)
    except ValueError as exc:
        raise ValueError(f"Frame {frame}, scene {e.get('scene')}, song {e.get('song')}, {exc}") from exc
    finally:
        e.quit()
        e.session.cleanup()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--setup", action="store_true", help="also trace immediate transfers on a copy")
    parser.add_argument("--pal", action="store_true")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    path = args.folder.resolve()
    image = (path/"Undertow.md").read_bytes()
    symbols = path/"symbol.txt"
    syms = {name: int(addr, 16) for addr, _, name in map(str.split, symbols.read_text().splitlines())}
    used = check_image(image, syms)
    print("PAL" if args.pal else "NTSC")
    with tempfile.TemporaryDirectory(prefix="dma_", dir=path) as temp:
        dest = Path(temp)
        shutil.copyfile(symbols, dest/"symbol.txt")
        (dest/"Undertow.md").write_bytes(image)
        report = dict(sha256=hashlib.sha256(image).hexdigest(), pal=args.pal,
                      original=inspect(dest, used, args.pal, False))
        if args.setup:
            setup_probe(dest, image, syms, used)
            report["setup_probe"] = inspect(dest, used, args.pal, True)
        if args.json:
            args.json.write_text(json.dumps(report,indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
