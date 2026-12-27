"""Reconstruct Horizon's wake from the music and the first gamepad.

Compare every pair of pixels in the independently evolved field with
the packed tiles which actually reached video RAM. Also check the sprite
reflections, all 224 horizontal offsets and the disappearing wave.
Use a full build beginning at Horizon or --pair horizon --sound.
"""
from pathlib import Path
import argparse
import sys
import numpy as np

DEMO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(DEMO))
from capture import open_core, pad_button
from check_sat import VDP,walk

# A deep-water ellipse at 4:1. Select the radius at each pixel pair centre.
y,x=np.indices((24,48))
ring=np.minimum(48,np.rint(np.sqrt((x+.5)**2+(2*y+1)**2)).astype(int))
ink=np.array([0,14,238,238,11,190,10,186,171,185],dtype=np.uint8)


def check(folder,pal,mode):
    addr=next(int(r.split()[0],16) for r in (folder/"symbol.txt").read_text().splitlines()
              if r.endswith(" music_pulse"))
    pulse=(folder/"Undertow.md").read_bytes()[addr:addr+768]
    previous=np.zeros(49,int)
    surface=previous.copy()
    last_note=last_chord=note=fields=nonzero=peak=0
    bounds=[-64,0]
    core="picodrive"
    e=open_core(folder,core,pal)
    try:
        vdp=VDP(e)
        for _ in range(120):
            e.step()
            if e.get("presents"):
                break
        for f in range(660):
            if f:
                chord={"high":"B+Up","low":"B+Down","idle":"",
                       "pulse":("","B+Down","B+Up","B")[(17*f//13)%4]}[mode]
                e.hold([pad_button(core,k) for k in chord.split("+") if k])
                e.step()
            t=f+(f//5 if pal else 0)
            if t>=660:
                break
            assert e.get("shown")==t and not any(e.get(k) for k in ("errors","fault","missed")),f
            chord=pulse[t]
            held=note
            note=e.get("lead_input")
            if t<30:
                continue
            reg,ram,mirror=vdp.read()
            hbase=(reg[13]&63)*1024
            pan=np.frombuffer(ram,"<i2",448,hbase).reshape(224,2)[:,1].astype(int)
            assert -64<=pan.min()<=pan.max()<=0,(t,pan.min(),pan.max())
            bounds=[max(bounds[0],int(pan.max())),min(bounds[1],int(pan.min()))]
            if t==30 or t>=542:
                continue
            beat,accent=divmod(chord,16)
            hit=36*beat if beat>last_chord//16+2 else 0
            hit+=24*accent if accent>last_chord%16+3 else 0
            if t in (31,312):
                hit=600
            hit+=480 if held and held!=last_note and t<498 else 0
            last_chord,last_note=chord,held
            surface[0]=max(min(hit,820) if t<510 else 0,previous[0]//2)
            v=surface[1:-1]-previous[1:-1]
            new=(surface[:-2]+surface[2:]+1)//2+v-(v+8)//16
            change=new-surface[1:-1]
            peak=max(peak,int(np.abs(change).max()))
            gain=(change-16*max(0,t-514))//8
            assert gain.min()>=-128 and gain.max()<128,(t,gain.min(),gain.max())
            profile=np.zeros(49,np.uint8)
            profile[1:-1]=ink[np.clip(gain,0,9)]
            previous,surface=surface,np.r_[previous[0],new,0]
            expect=profile[ring]
            # Each hardware sprite groups tiles by column, then row.
            blob=np.frombuffer(ram,"<u2",576,1170*32).astype(">u2").view(np.uint8)
            got=blob.reshape(12,3,8,4).transpose(1,2,0,3).reshape(24,48)
            assert np.array_equal(got,expect),(t,np.count_nonzero(got!=expect))
            sat=(reg[5]&126)<<9
            sprites,problem=walk(ram[sat:sat+640],mirror)
            assert not problem,problem
            for i,s in enumerate(sprites[-12:]):
                group,corner=divmod(i,4)
                start=160+32+pan[0]
                left,top=not corner%2,corner<2
                dx=-32*(1+group) if left else 32*group
                flags=0xe000|(0x0800 if left else 0)|(0x1000 if top else 0)
                assert (s.x,s.y,s.tile,s.w,s.h)==(start+dx,160 if top else 184,
                                                   flags|(1170+12*group),32,24),(t,i,s)
            fields+=1
            nonzero+=int(bool(got.any()))
        assert fields==(426 if pal else 511) and not got.any(),fields
        print("PAL" if pal else "NTSC",mode,fields,"fields,",fields*2304,
              "quadrant pixels,",nonzero,"lit fields, peak speed",peak,
              "and panorama offset",bounds[1],"to",bounds[0])
    finally:
        e.quit()
        e.session.cleanup()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",nargs="?",type=Path,default=DEMO.parent/"out/undertow")
    p.add_argument("--play",nargs="+",default=["idle","high","low","pulse"])
    args=p.parse_args()
    for region in (False,True):
        for style in args.play:
            check(args.folder.resolve(),region,style)
