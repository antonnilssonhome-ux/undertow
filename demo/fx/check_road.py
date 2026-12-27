"""Measure Flight's projected highway directly in the VDP scroll table.

A 512-pixel map wraps at its edge. Measure the shortest displacement on
each scanline still occupied by the road in both pictures. A change of
horizon or the water rising over a row should not count as a camera turn.
"""
import argparse
from pathlib import Path
import math
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from check_sat import VDP
from check_dma import require
from check_solo import buttons
from host import open_core, pad_button


def check_swell(t,top,rows):
    """Check all rows, including the staggered edge, against the two banks."""
    y=np.arange(top,224)
    if t<=336:
        front=240
    else:
        phase=(t-336)*128//48
        weight=(12*phase+256-round(256*math.cos(math.pi*phase/128))+2)//4
        front=240-((256-top)*weight+256)//512
    offsets=np.array([0,10,5,14,2,7,12,4,9,1,15,6,11,3,8,13])
    wet=y+2*offsets[y%16]>=front+15
    source=(rows[top:]+y)&511
    require(np.array_equal(source[wet],127+top-y[wet]),f"Bad reflection at {t}")
    require(np.array_equal(source[~wet]&255,128+y[~wet]-top),f"Bad roadway at {t}")
    # Exclude just the intentionally refracted band from camera metrics.
    return 224 if t<=336 else max(top,min(224,front-24))


def trace(folder,pal,mode):
    e=open_core(folder,"picodrive",pal)
    frames=[]
    try:
        vdp=VDP(e)
        keys={m:pad_button("picodrive",k) for m,k in ((1,"Up"),(2,"Down"),(32,"B"))}
        for _ in range(1400):
            pad=buttons(mode,len(frames),80 if pal else 96)
            e.hold([key for mask,key in keys.items() if mask&pad])
            e.step()
            require(not (e.get("missed") or e.get("fault") or e.get("errors")),"Flight timing")
            if not e.get("on_screen") or e.get("entry_time")!=768:
                continue
            t=e.get("shown")
            if t>=384:
                break
            regs,ram,_=vdp.read()
            require(regs[11]&3==3 and regs[13]==0x3d,"Flight line scroll")
            x=np.frombuffer(ram,"<i2",448,0xf400).reshape(224,2)[:,1].astype(int)+256
            start=int(e._words[e.syms["scan_data"]//2+1])//2
            top=128-int(e._words[start+1])
            require(99<=top<=115,"Bad horizon")
            rows=np.array(e._words[start+1:start+448:2],dtype=int)
            bottom=check_swell(t,top,rows)
            frames.append((t,top,bottom,x))
    finally:
        e.quit()
        e.session.cleanup()
    scale=6/5 if pal else 1
    require([r[0] for r in frames]==[int(i*scale) for i in range(320 if pal else 384)],"Incomplete road")
    return frames


def metrics(frames):
    x=np.array([r[3] for r in frames])
    y=np.arange(224)
    present=np.array([(y>=a)&(y<b) for _,a,b,_ in frames])
    step=((np.diff(x,axis=0)+256)%512-256)*(present[:-1]&present[1:])
    change=np.diff(step,axis=0)*(present[:-2]&present[1:-1]&present[2:])
    return step,change,present


def ideal(time,y):
    # Evaluate the parabola directly with real-valued positions and phase.
    angle=math.pi/128
    swing=math.sin(2*time*angle)
    d=y-(107+8*swing)
    slope=(math.sin((2*time+160)*angle)-swing)/2
    ramp=(1-math.cos(math.pi*max(0,min(1,(time-144)/24))))/2
    curve=3*math.sin((time+46)*angle)*ramp/256
    return 160+35*swing+d*slope+curve*d*(d-1)/2


def check(folder,pal,mode):
    frames=trace(folder,pal,mode)
    step,change,present=metrics(frames)
    peak=int(np.abs(step).max())
    accel=int(np.abs(change).max())
    rate="PAL" if pal else "NTSC"
    desc=f"{rate} {mode}, {len(frames)} frames, {present.sum():,} road rows, peak {peak} px, change {accel}"
    if mode=="idle":
        # Look at the centre of the output pixel when comparing with the
        # floating-point prediction. The ROM truncates each scroll value.
        err=0
        for i,(_,a,b,actual) in enumerate(frames):
            if a<b:
                expected=ideal(i*(6/5 if pal else 1),np.arange(a,b))
                err=max(err,float(np.max(abs(actual[a:b]+.5-expected))))
        desc+=f", max projection error {err:.3f} px"
        print(desc,flush=True)
        require(err<1.6 and peak<=(6 if pal else 5) and accel<=2,desc)
    else:
        print(desc,flush=True)
        require(peak<=12 and accel<=6,desc)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    folder=p.parse_args().folder.resolve()
    for pal in (False,True):
        for mode in ("idle","sweep"):
            check(folder,pal,mode)
