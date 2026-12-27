"""Audit sprites in a compiled UNDERTOW cartridge with PicoDrive.

Run python -B demo/check_sat.py out/undertow and repeat with --pal.
The sample is the VDP state after VBlank. Ticks refer to this state.
The PicoDrive video callback returns its picture one refresh later.

Y, size and link come from PicoVideoSave's internal SAT words. Attribute
and X come from VRAM at the address selected by register 5. This matters
on the first refresh at a new address, when DMA ran at the old register
setting. Occupancy includes offscreen X and transparent sprite rows.
The lost and diff columns count opaque sprite samples before background
priority and colour operations. Use a frame capture to verify visibility.
"""
import argparse
from collections import Counter
import csv
import ctypes
import json
from pathlib import Path
import struct
import sys
from typing import NamedTuple

ROOT=next(p for p in Path(__file__).resolve().parents if (p/"demo"/"capture.py").is_file())
sys.path.insert(0,str(ROOT/"demo"))
from capture import open_core,pad_script


class VDP:
    """Read PicoSEXT chunks in memory. Never save or reload a state."""
    def __init__(self,emu):
        self.core=emu.core
        self.buf=ctypes.create_string_buffer(self.core.retro_serialize_size())
        self.data=memoryview(self.buf).cast("B")
        self.tested=False

    def read(self):
        if not self.core.retro_serialize(self.buf,len(self.buf)):
            raise RuntimeError("PicoDrive snapshot failed")
        d=self.data
        if d[:12]!=b"PicoSEXT\x91\x01\0\0":
            raise ValueError("Check PicoDrive state format")
        # PicoDrive pico/state.c, pico/videoport.c PicoVideoSave.
        # Audio chunks can change size. Locate these afresh on each read.
        pos=12
        chunks={}
        while pos+5<=len(d):
            tag,size=struct.unpack_from("<BI",d,pos)
            pos+=5
            if not tag or not size or pos+size>len(d):
                break
            if tag in (3,8,58):
                chunks[tag]=d[pos:pos+size]
                if len(chunks)==3:
                    break
            pos+=size
        if {k:len(v) for k,v in chunks.items()}!={3:65536,8:64,58:376}:
            raise ValueError("Check PicoDrive VRAM, VDP and register chunk sizes")
        vram=chunks[3]
        if not self.tested:
            addr=self.core.retro_get_memory_data(3)
            if not addr or self.core.retro_get_memory_size(3)!=65536 or \
                    vram!=ctypes.string_at(addr,65536):
                raise ValueError("VRAM snapshot differs from the direct libretro view")
            self.tested=True
        return chunks[8],vram,chunks[58][-320:]


class Sprite(NamedTuple):
    slot:int
    y:int
    w:int
    h:int
    tile:int
    x:int


def walk(table,mirror):
    """Follow all linked slots in hardware order, including hidden ones."""
    chain=[]
    seen=set()
    k=0
    while True:
        if k>=80:
            return chain,f"outside SAT at slot {k}"
        if k in seen:
            return chain,f"cycle back to slot {k}"
        seen.add(k)
        y,size,attr,x=struct.unpack_from("<4H",table,k*8)
        if mirror is not None:
            y,size=struct.unpack_from("<HH",mirror,k*4)
        chain.append(Sprite(k,(y&511)-128,8+8*((size>>10)&3),
                            8+8*((size>>8)&3),attr,(x&511)-128))
        k=size&127
        if not k:
            return chain,""


def pressure(chain):
    # At most 80*32 dots, so both counters fit in one integer.
    delta=[0]*225
    zeros=set()
    for s in chain:
        top=max(s.y,0)
        end=min(s.y+s.h,224)
        if top<end:
            total=s.w*128+1
            delta[top]+=total
            delta[end]-=total
            if s.x==-128:
                zeros.update(range(top,end))
    line=slots=dots=0
    counts=[]
    widths=[]
    for y,add in enumerate(delta[:-1]):
        line+=add
        n=line&127
        width=line>>7
        if n>slots: slots=n
        if width>dots: dots=width
        if n>20: counts.append(y)
        if width>320: widths.append(y)
    return slots,dots,counts,widths,zeros


def ink(vram,s,y):
    """Opaque pixels on one row, in screen order. VRAM is word-swapped."""
    row=y-s.y
    if s.tile&0x1000:
        row=s.h-1-row
    for i in range(max(0,-s.x),min(s.w,320-s.x)):
        col=s.w-1-i if s.tile&0x800 else i
        tile=(s.tile+(col//8)*(s.h//8)+row//8)&2047
        pair=vram[(tile*32+(row&7)*4+(col&7)//2)^1]
        colour=pair&15 if col&1 else pair>>4
        if colour:
            yield i,(s.tile&0xe000)|colour


def losses(vram,chain,over,zeros):
    """Count first opaque samples lost before plane priority and blending."""
    masked=set()
    lost=Counter()
    for y in sorted(set(over)|zeros):
        budget=320
        seen_x=blocked=False
        row=[s for s in chain if s.y<=y<s.y+s.h]
        # Following a dot overflow, even a leading raw X of zero can mask.
        if y in zeros and y-1 in over:
            previous=[s.w for s in chain if s.y<=y-1<s.y+s.h]
            seen_x=sum(previous[:20])>320
        used=set()
        for i,s in enumerate(row):
            if s.x!=-128:
                seen_x=True
            elif seen_x and i<20 and budget>0:
                masked.add(y)
                blocked=True
            for dx,_ in ink(vram,s,y):
                x=s.x+dx
                if x in used:
                    continue
                used.add(x)
                if i>=20 or dx>=budget or blocked:
                    cause="count" if i>=20 else "width" if dx>=budget else "mask"
                    lost[(cause,s.slot)]+=1
            budget-=s.w
    return len(masked),lost


def picture(vram,chain):
    # Only needed if active internal links disagree with the table in VRAM.
    samples={}
    for s in chain:
        for y in range(max(s.y,0),min(s.y+s.h,224)):
            for dx,colour in ink(vram,s,y):
                samples.setdefault((s.x+dx,y),colour)
    return samples


def check_frame(reg,vram,mirror):
    if not reg[12]&1 or reg[12]&6 or reg[1]&8:
        raise ValueError("Expected 320 by 224 progressive video")
    base=(reg[5]&0x7e)<<9
    table=vram[base:base+640]
    sprites,problem=walk(table,mirror)
    count,dots,counts,widths,zeros=pressure(sprites)
    over=set(counts)|set(widths)
    masked,lost=losses(vram,sprites,over,zeros)
    stale=any(mirror[4*s.slot:4*s.slot+4]!=table[8*s.slot:8*s.slot+4] for s in sprites)
    changed=0
    if stale:
        other,_=walk(table,None)
        a,b=picture(vram,sprites),picture(vram,other)
        changed=sum(a.get(k)!=b.get(k) for k in a.keys()|b.keys())
    return dict(sat=f"{base:04x}",links=len(sprites),sprites=count,dots=dots,
                excess=len(over),over_count=len(counts),over_dots=len(widths),
                first=min(over|zeros,default=""),x0=len(zeros),
                masked=masked,lost=sum(lost.values()),stale=int(stale),changed=changed,
                error=problem,detail=" ".join(f"{cause}#{i}={n}" for (cause,i),n in lost.items()))


def inspect(folder,pal,frames,pad=""):
    program=json.loads((folder/"program.json").read_text())
    ticks=sum(p[2]*96 for p in program)
    if frames is None:
        frames=((ticks*5+5)//6 if pal else ticks)+1
    keys=pad_script("picodrive",pad)
    emu=open_core(folder,"picodrive",pal)
    try:
        emu.hold(keys.get(0,[]))
        snap=VDP(emu)
        for _ in range(120):
            if emu.get("presents"):
                break
            emu.step()
        else:
            raise RuntimeError("No first frame")
        last=None
        missed=0
        for frame in range(frames):
            if frame:
                emu.hold(keys.get(frame,[]))
                emu.step()
            if emu.get("errors") or emu.get("fault"):
                raise RuntimeError(f"ROM fault at {frame}")
            if emu.get("missed")!=missed:
                missed=emu.get("missed")
                print(f"Timing warning at {frame}, missed deadlines {missed}",file=sys.stderr)
            reg,vram,mirror=snap.read()
            if not reg[1]&0x40:
                last=None
                continue
            part=program[emu.get("scene")]
            # PicoDrive can return halfway through the music tick. Use
            # the reveal stamp and physical field count for an exact time.
            if last!=part:
                first=frame
                entry=emu.get("entry_time")
                last=part
            elapsed=frame-first
            song=(entry+elapsed+(elapsed//5 if pal else 0))%12288
            yield dict(frame=frame,scene=part[1],song=song,t=song-96*part[0],
                       shown=emu.get("shown"),**check_frame(reg,vram,mirror))
    finally:
        emu.quit()
        emu.session.cleanup()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",nargs="?",type=Path,default=ROOT/"out/undertow")
    parser.add_argument("--pal",action="store_true")
    parser.add_argument("--frames",type=int)
    parser.add_argument("--pad",default="",help="e.g. 48-200=B+Up")
    parser.add_argument("--csv",type=Path,help="write one row per displayed refresh")
    args=parser.parse_args()
    rows=list(inspect(args.folder.resolve(),args.pal,args.frames,args.pad))
    if not rows:
        raise SystemExit("No visible pictures")
    if args.csv:
        with args.csv.open("w",newline="") as stream:
            out=csv.DictWriter(stream,fieldnames=rows[0])
            out.writeheader()
            out.writerows(rows)
    print(("PAL" if args.pal else "NTSC"),len(rows),"displayed refreshes")
    print("Scene         frames    SAT at local tick          links   line   dots   >20   >320    X=0   mask   lost  stale   diff")
    for name in dict.fromkeys(r["scene"] for r in rows):
        view=[r for r in rows if r["scene"]==name]
        bases=", ".join(dict.fromkeys(r["sat"]+"@"+str(r["t"]) for i,r in enumerate(view)
                                     if not i or r["sat"]!=view[i-1]["sat"]))
        maximum=[max(r[key] for r in view) for key in ("links","sprites","dots")]
        totals=[sum(r[key] for r in view) for key in
                ("over_count","over_dots","x0","masked","lost","stale","changed")]
        print(f"{name:12} {len(view):7}    {bases:26}"," ".join(f"{v:6}" for v in maximum+totals))
    print("Maxima per frame and scanline, then totals for over-limit lines, X=0 lines,")
    print("masked lines, lost sprite pixels, stale tables and changed sprite pixels.")
    for metric in ("links","sprites","dots"):
        r=max(rows,key=lambda x:x[metric])
        print(f"Peak {metric} {r[metric]} in {r['scene']} at t={r['t']}, frame {r['frame']}")
    notes=[r for r in rows if (r["x0"] or r["stale"]) and not r["changed"] and not r["lost"]]
    if notes:
        print(len(notes),"refreshes with X=0 or differing links and no affected sprite samples.")
        for r in notes[:3]:
            print(r)
    bad=[r for r in rows if r["error"] or r["excess"] or r["lost"] or r["changed"]]
    if bad:
        for r in bad[:12]:
            print(r)
        raise SystemExit(f"{len(bad)} suspect refreshes. Use --csv for details.")


if __name__=="__main__":
    main()
