"""Account for every occupied byte of a linked UNDERTOW cartridge.

Group by owner of the input section, including its share of handoff code.
Executable sections may contain inline constants and tables. This is a
linker map, not an estimate of the number of hand-written instructions.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import struct


PLATES = {"horizon":"Horizon", "wordmark":"Horizon", "wings":"Horizon",
          "bay":"Flight", "gate":"Flight", "buoys":"Flight",
          "oracle":"Siren", "prism":"Siren", "shell":"Maelstrom"}
EFFECT = {"water":"Horizon", "eclipse":"Eclipse", "stream":"Flight", "common":"System",
          "polar":"Maelstrom", "film":"Medusa", "swim":"Temple", "spectrum":"Current",
          "orbit":"Coda", "prism":"Siren"}


def owner(section, obj):
    if section == "*fill*":
        return "Alignment"
    if section == ".rodata.root":
        return "Shared radius table"
    if obj == "fx_plates.s.o":
        return PLATES[section.split(".")[-1].removeprefix("plate_")]
    if obj.startswith("fx_"):
        name = obj[3:].split(".")[0]
        return EFFECT.get(name, name.title())
    if obj.endswith("_tables.c.o") or obj.startswith(("libgcc.a", "demo_")):
        return "System"
    group = obj.split("_")[0]
    return "Geometry and Ascent" if group=="geometry" else group.title()


def measure(folder):
    image=(folder/"Undertow.md").read_bytes()
    syms={w[2]:int(w[0],16) for line in (folder/"symbol.txt").read_text().splitlines()
          if len(w:=line.split())==3}
    used=syms["_init_src"] + syms["_init_end"] - syms["_init_start"]
    if len(image)>4194304 or image[used:] != bytes([255])*(len(image)-used):
        raise ValueError("Check ROM length and padding")
    check=sum(w[0] for w in struct.iter_unpack(">H",memoryview(image)[512:])) & 65535
    if check!=int.from_bytes(image[398:400],"big") or int.from_bytes(image[420:424],"big")+1!=len(image):
        raise ValueError("Header does not match cartridge")
    linked=(folder/"link.map").read_text(encoding="utf-8",errors="replace")
    rom=linked.split("Linker script and memory map",1)[1].split("\n.data",1)[0]
    parts=re.findall(r"^ (\.[^\s]+|\*fill\*)[ \t]*(?:\n[ \t]*)?(0x\w+)\s+(0x\w+)([^\n]*)",rom,re.M)
    groups=defaultdict(lambda:dict(text=0,constants=0,total=0))
    cursor=0
    for symbol,start,length,filename in parts:
        if int(start,16)!=cursor:
            raise ValueError(f"Unaccounted range or overlap at {cursor:06X}")
        amount=int(length,16)
        tag=owner(symbol,PureWindowsPath(filename.strip()).name)
        block=groups[tag]
        block["text" if symbol.startswith((".text",".vectors")) else "constants"]+=amount
        block["total"]+=amount
        cursor+=amount
    if cursor!=used or used!=len((folder/"image.bin").read_bytes()):
        raise ValueError("Occupied bytes disagree with the link map or flat image")
    arena=int(re.search(r"\n \.arena +0x\w+ +(0x\w+)",linked)[1],16)
    reel=(folder/"reel.h")
    film=int(re.search(r"#define FILM_END (\d+)",reel.read_text())[1]) if "Medusa" in groups and reel.exists() else 0
    result=dict(sha256=hashlib.sha256(image).hexdigest(),checksum=f"{check:04X}",
                occupied=used,image=len(image),padding=len(image)-used,available=4194304-used,
                work=syms["_bss_end"]-0xffff0000,arena=arena,stack=2**32-syms["_bss_end"],
                stored_film=film,sections=len(parts),groups=dict(sorted(groups.items())))
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",nargs="?",type=Path,default=Path(__file__).resolve().parents[1]/"out/undertow")
    p.add_argument("--json",type=Path)
    args=p.parse_args()
    b=measure(args.folder)
    print(f"{'Linker group':<23}{'Text':>10}{'Constants':>12}{'Total':>12}")
    for name,row in b["groups"].items():
        print(f"{name:<23}{row['text']:>10,}{row['constants']:>12,}{row['total']:>12,}")
    print(f"{b['occupied']:,} bytes occupied, {b['padding']:,} padding, {b['image']:,} bytes on cart")
    print(f"RAM {b['work']:,} including {b['arena']:,} shared, {b['stack']:,} left for stack")
    print(f"Film stream {b['stored_film']:,}, checksum {b['checksum']}, SHA256 {b['sha256']}")
    if args.json:
        args.json.write_text(json.dumps(b,indent=2)+"\n",encoding="utf-8")
