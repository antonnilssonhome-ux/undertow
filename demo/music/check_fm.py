"""Trace both Z80 packets and the FM registers in the unmodified show.

The pinned BlastEm core serializes the Z80 program and both register
banks. Locate them by the code and the opening chord on each run. The
test makes no assumptions about where the core stores these structures.
"""
from pathlib import Path
import argparse
import ctypes
import hashlib
import json
import sys
import numpy as np

from check import packet, TICKS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from check_dma import require
from host import ROOT, open_core, library


def find_bank(state,values,port):
    bank=np.frombuffer(state,dtype=np.uint8)
    hot=[(reg,value) for (p,reg),value in values.items() if p==port and reg>=48 and value]
    require(len(hot)>20, "Too few distinctive bytes in the opening chord")
    reg,value=hot[0]
    starts=np.flatnonzero(bank==value)-reg
    starts=starts[(starts>=0)&(starts+0xb7<=len(bank))]
    for reg,value in hot[1:]:
        starts=starts[bank[starts+reg]==value]
    require(len(starts)==1,("Expected one matching FM bank",port,starts))
    return int(starts[0])


def packets(rom,symbols,pal):
    head=symbols["score_bytes"]
    score=[]
    for i in range(TICKS):
        actions,_,head=packet(rom,head)
        score.append(actions)
    require(not score[-1],"The last tick must be empty")
    opening=packet(rom,symbols["keyframes"])[0]
    prev=-1
    count=10240 if pal else 12288
    # Continue for a bar after the loop point so we see the restore again.
    for field in range(count+count//128):
        f=field%count
        tick=f*6//5 if pal else f
        twice=bool(f and tick==prev+2)
        yield tick,twice,opening if not f else score[tick-1]+score[tick] if twice else score[tick]
        prev=tick


def inspect(folder,pal):
    rom=(folder/"Undertow.md").read_bytes()
    symbols={w[2]:int(w[0],16) for line in (folder/"symbol.txt").read_text().splitlines() if len(w:=line.split())==3}
    require(len(json.loads((folder/"program.json").read_text()))==16,"Build the full demo first")
    tide=rom[symbols["tide"]:symbols["tide"]+512]
    drums=rom[symbols["percussion"]:symbols["percussion"]+6628]
    ym={}
    active={}
    page=2
    checks=writes=bursts=doubles=triggers=0
    peak=0
    e=open_core(folder,"blastem",pal)
    try:
        size=e.core.retro_serialize_size()
        state=ctypes.create_string_buffer(size)
        for _ in range(90):
            e.step()
            if e.get("presents"):
                break
        require(e.get("presents")==1, "Missing first presentation")
        for i,(tick,twice,actions) in enumerate(packets(rom,symbols,pal)):
            if i:
                e.step()
            require(e.get("music_due")==tick+1 and not (e.get("missed") or e.get("fault") or e.get("errors")),
                    ("Playback error",i,tick))
            if actions:
                active[page]=bytes(b for pair in actions for b in pair)+b"\xff"
                page=6-page
                bursts+=1
                peak=max(peak,len(actions))
            doubles+=int(twice)
            for op,value in actions:
                if op==0xfe:
                    triggers+=1
                else:
                    reg=tide[256+op]
                    ym[op&1,reg]=value
                    writes+=1
            require(e.core.retro_serialize(state,size),("Save state",i))
            s=state.raw
            if not i:
                z=s.find(tide)
                require(z>=0 and s.count(tide)==1,"Z80 signature")
                bases=[find_bank(s,ym,port) for port in (0,1)]
            require(s[z:z+512]==tide,("Kernel changed or packet waiting",i))
            require(s[z+0x600:z+0x600+len(drums)]==drums,("Drum bank",i))
            for p,payload in active.items():
                pos=z+(p<<8)
                require(s[pos:pos+len(payload)]==payload,("Packet data",i,p))
            for (p,reg),value in ym.items():
                got=s[bases[p]+reg]
                if got!=value:
                    raise ValueError(f"Tick {tick}, field {i}, YM port {p} register {reg:02x} expected {value:02x}, got {got:02x}")
            checks+=len(ym)
    finally:
        e.quit()
        e.session.cleanup()
    return dict(sha256=hashlib.sha256(rom).hexdigest(),core_sha256=hashlib.sha256(library("blastem").read_bytes()).hexdigest(),
                pal=pal,fields=i+1,double_ticks=doubles,packets=bursts,peak_pairs=peak,drum_commands=triggers,
                fm_commands=writes,registers=len(ym),register_comparisons=checks,errors=0)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",nargs="?",type=Path,default=ROOT/"out/undertow")
    p.add_argument("--pal",action="store_true")
    p.add_argument("--json",type=Path)
    args=p.parse_args()
    result=inspect(args.folder.resolve(),args.pal)
    print(result)
    if args.json:
        args.json.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
