"""Build the freestanding 68000 show with the SGDK GCC toolchain."""
from pathlib import Path
import argparse
import concurrent.futures
import hashlib
import json
import math
import os
import re
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SGDK = Path(os.environ.get("GDK", ROOT / "toolchain" / "SGDK")).resolve()
BIN = SGDK / "bin"
SIZE_LIMIT = 4 * 1024 * 1024

# First bar, scene, number of 60 Hz ticks reserved for the following cut.
PROGRAM = [
    (0, "horizon", 5), (8, "flight", 6), (16, "geometry", 3), (28, "maelstrom", 6),
    (32, "medusa", 4), (40, "bloom", 8), (48, "optics", 7), (60, "fracture", 4),
    (64, "siren", 5), (72, "trench", 4), (80, "temple", 6), (88, "current", 4),
    (96, "reactor", 6), (104, "ascent", 3), (112, "daybreak", 4), (120, "coda", 4)
]

def run(args, **kw):
    return subprocess.run(list(map(str, args)), cwd=ROOT, check=True, **kw)


def write(path, data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)


def header():
    def field(item, n):
        assert len(item) <= n
        return item.encode("ascii").ljust(n)
    title = field("UNDERTOW", 48)
    h = (field("SEGA MEGA DRIVE", 16) + field("(C)UTOW 2026.DEC", 16) + title * 2
         + field("GM 00001280-00", 14) + bytes(2) + field("J", 16)
         + struct.pack(">IIII", 0, 0, 0xff0000, 0xffffff) + b" " * 24
         + field("UNDERTOW / STOCK MD / STEREO", 40) + field("JUE", 16))
    assert len(h) == 256
    return h


def make_program(out, only, start, sound, pair, defines, cold):
    pair_names = []
    if pair:
        names = [name for bar,name,lead in PROGRAM]
        at = names.index(pair)
        pair_names = [pair, names[(at+1)%len(names)]]
    parts = [(startbar, name, endbar - startbar, lead)
             for (startbar, name, lead), endbar in zip(PROGRAM, [p[0] for p in PROGRAM[1:]] + [128])
             if (not only or name == only) and (not pair or name in pair_names)]
    if pair:
        parts.sort(key=lambda p:pair_names.index(p[1]))
    joined = set()
    if not only and not cold:
        for i,(_,name,_,_) in enumerate(parts):
            if pair and i!=1:
                continue
            flag = "LINK_"+name.upper()
            if not any(d.split("=")[0]==flag for d in defines):
                defines.append(flag+"=1")
            elif flag+"=0" in defines:
                continue
            joined.add(name)
            parts[i-1] = (*parts[i-1][:3],0)
    if only in ("music", "test"):
        parts = [(0, "test", 128, 1)]
    if not parts:
        raise SystemExit("Unknown scene " + str(only))
    first = [p[1] for p in parts].index(start) if start else 0
    code = ['#define PART_COUNT %d' % len(parts), '#define FIRST_PART %d' % first]
    data = ['#include "md.h"', 'const s16 sin256[256] = {' +
            ','.join(str(round(256*math.sin(math.tau*i/256))) for i in range(256)) + '};']
    if not sound:
        data += ['void music_init(void){}', 'void music_tick(u16 t){}']
        hits = [(max(0, 15-i%24*2) << 4) + max(0, 15-i%12*4) for i in range(12288)]
        data.append("const u8 music_pulse[12288] = {" + ','.join(map(str, hits)) + "};")
    entries = []
    for bar, part, length, lead in parts:
        code.append(f"void {part}_init(void);\nvoid {part}_draw(u16);")
        join = part+"_join" if part in joined else "0"
        if part in joined:
            code.append(f"void {join}(void);")
        entries.append(f"    {{ {part}_init, {part}_draw, {join}, {bar*96}, {length*96}, {lead} }}")
        if part == "test":
            data += ['void test_init(void) {',
                     '    u16 *map = (u16 *)work; memset(map,0x12,32); vram(32,map,32);',
                     '    for(int i=0;i<2048;i++) map[i] = (i>>6) & 1;',
                     '    vram(PLANE_B,map,4096); }',
                     'void test_draw(u16 t) {',
                     '    u16 *pal=(u16*)work; u8 p = pulse(t);',
                     '    pal[0]=0x202; pal[1]=0x624 | ((p>>4)&14)<<4; pal[2]=0xc86| (p&14);',
                     '    cram(0,pal,6); }']
    code += ['static const Part parts[] = {', ',\n'.join(entries), '};']
    write(out / "program.h", '\n'.join(code)+'\n')
    write(out / "tables.c", '\n'.join(data)+'\n')
    write(out / "program.json", json.dumps(parts))
    return {p[1] for p in parts},joined


def short_saves(text):
    """Split long register saves on foreground paths with a live CRAM IRQ.

    The 68000 cannot take an interrupt halfway through MOVEM. In either
    addressing mode the CPU visits set mask bits from low to high. For
    predecrement the assembler has already reversed the register numbering.
    Preserve that bit order and give each long its own interrupt boundary.
    """
    def split(m):
        begin,mask,end=m.groups()
        regs=["%d"+str(i) for i in range(8)]+["%a"+str(i) for i in range(8)]
        if end:
            regs.reverse()
        return "\n".join("\tmove.l "+(reg+",-(%sp)" if end else "(%sp)+,"+reg)
                         for i,reg in enumerate(regs) if int(mask)&(1<<i))
    for expr in (r"^([ \t]*movem\.l\s+#)(\d+)(,-\(%sp\))$",
                 r"^([ \t]*movem\.l\s+\(%sp\)\+,#)(\d+)()$"):
        text=re.sub(expr,split,text,flags=re.M)
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT/"out"/"undertow")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--only", help="build a single scene for profiling, or music or test")
    group.add_argument("--pair", choices=[x[1] for x in PROGRAM], help="the named scene and its successor")
    parser.add_argument("--cold", action="store_true", help="test normal loads in place of continuous cuts")
    parser.add_argument("--sound", action="store_true", help="use soundtrack in single-scene build")
    parser.add_argument("--mix", choices=("original","A","B","air","sparkle","blend"), default=None,
                        help="select the chip arrangement when generating the score")
    parser.add_argument("--start", help="set initial scene")
    parser.add_argument("--skip-gen", action="store_true", help="reuse generated data")
    parser.add_argument("--define", "-D", action="append", default=[])
    args = parser.parse_args()
    if args.skip_gen and args.mix is not None:
        parser.error("--skip-gen reuses the existing score. Generate the selected mix first.")
    if args.mix is None:
        args.mix = "blend"
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    write(out / "header.bin", header())
    sound = bool(args.sound or args.only in (None, "music"))
    requested,joined = make_program(out,args.only,args.start,sound,args.pair,args.define,args.cold)
    sources = [HERE/"boot.s", HERE/"keys.s", HERE/"engine.c", out/"tables.c"]
    groups = []
    if sound:
        groups.append(("music", "compose.py"))
    modules = {"geometry", "optics", "trench", "reactor", "fracture", "daybreak"}
    for name in sorted(modules):
        if name in requested or (name == "geometry" and "ascent" in requested):
            groups.append((name, "generate.py"))
    if requested - modules - {"test","ascent"}:
        groups.append(("fx","generate.py"))
    for name, generator in groups:
        d = HERE / name
        if not args.skip_gen and (d / generator).exists():
            extra = ["--only", args.only] if name == "fx" and args.only else []
            if name == "music":
                extra = ["--mix", args.mix]
            run([sys.executable, d/generator, "--out", out, *extra])
        sources.extend(sorted(p for p in d.iterdir() if p.suffix in (".s",".S",".c")))
    gcc = BIN / "gcc.exe"
    flags = ["-m68000", "-B"+BIN.as_posix()+"/", "-O3", "-fomit-frame-pointer",
             "-fno-builtin", "-ffreestanding", "-fno-strict-aliasing", "-fwrapv", "-Wall",
             "-Wextra", "-Wno-unused-parameter", "-Wno-shift-negative-value",
             "-ffunction-sections", "-fdata-sections", "-fno-web", "-fno-gcse",
             "-I"+str(HERE), "-I"+str(out), "-I"+str(SGDK/"inc")]
    flags.extend("-D"+s for s in args.define)

    def build(src):
        obj = out / (src.parent.name + "_" + src.name + ".o")
        asm = ["-x", "assembler-with-cpp", "-Wa,--register-prefix-optional,--bitwise-or,-I"+out.as_posix()] if src.suffix != ".c" else []
        # These foreground units run while A5 and A6 belong to the
        # horizontal IRQ. The IRQ advances A5 across every scan line.
        uses_raster = {"current.c","siren.c"}
        if "horizon" in joined:
            uses_raster.update(("eclipse.c","coda.c","horizon.c","common.c"))
        fixed = ["-ffixed-a5", "-ffixed-a6"] if src == HERE/"engine.c" or (
            src.parent == HERE/"fx" and src.name in uses_raster) else []
        tight = src in (HERE/"engine.c", HERE/"fx"/"siren.c", HERE/"fx"/"current.c")
        if tight:
            # Bound GCC's longest MOVEM so the first palette write of a
            # line can make its slot even when interrupting a prologue.
            fixed.extend(["-ffixed-d5","-ffixed-d6","-ffixed-d7"])
            listing=obj.with_suffix(".s")
            run([gcc,*flags,*fixed,"-S",src,"-o",listing])
            write(listing,short_saves(listing.read_text(encoding="utf-8")))
            run([gcc,"-B"+BIN.as_posix()+"/","-m68000","-x","assembler","-c",listing,"-o",obj])
        else:
            run([gcc, *flags, *fixed, *asm, "-c", src, "-o", obj])
        if fixed:
            # A local array can force an A6 frame pointer even with
            # -ffixed-a6. Check actual instructions before linking.
            listing=run([BIN/"objdump.exe","-d",obj],stdout=subprocess.PIPE).stdout
            clash=re.search(rb"^.*%(?:fp|a[56])\b.*$",listing,re.M)
            if clash:
                raise RuntimeError(f"{src.name} uses a register reserved for the raster IRQ. "
                                   +clash[0].decode("ascii","replace").strip())
            if tight:
                masks=re.findall(rb"\b(?:48e7|4cdf)\s+([0-9a-f]{4})\s+movem",listing)
                if masks:
                    raise RuntimeError(f"{src.name} has an unsplit MOVEM on the raster path.")
        return obj

    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        objects = list(pool.map(build, sources))
    elf = out / "Undertow.elf"
    run([gcc, "-B"+BIN.as_posix()+"/", "-m68000", "-n", "-nostdlib", "-T", HERE/"cart.ld",
         *objects, SGDK/"lib/libgcc.a", "-Wl,--gc-sections,-Map="+(out/"link.map").as_posix(), "-o", elf])
    rom = out/"Undertow.md"
    raw = out/"image.bin"
    run([BIN/"objcopy.exe", "-O", "binary", elf, raw])
    symbols = run([BIN/"nm.exe", "-n", elf], stdout=subprocess.PIPE).stdout
    write(out/"symbol.txt", symbols)
    data = bytearray(raw.read_bytes())
    size = len(data)
    if size > SIZE_LIMIT:
        raise SystemExit("ROM exceeds 32 Mbit")
    data.extend(b"\xff" * (-size % 0x10000))
    struct.pack_into(">I",data,0x1a4,len(data)-1)
    checksum = sum(word[0] for word in struct.iter_unpack(">H",memoryview(data)[512:])) & 65535
    struct.pack_into(">H",data,0x18e,checksum)
    write(rom, data)
    run([BIN/"size.exe", elf])
    print(f"{rom}   {size:,} bytes used, {len(data):,} bytes on cart, checksum {checksum:04X}")
    print("SHA256", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
