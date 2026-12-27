"""Verify a Trench diagnostic ROM against an independent ray projector.

python demo/build.py --only trench --sound -D TRENCH_CHECK --out out/trench-check
python demo/trench/check.py out/trench-check
"""
import argparse
import math
from pathlib import Path
import re
import sys

import numpy as np

from generate import DEPTH, FOG_ROWS, SHARED, EYE_BIAS, EYE_ROWS, MATERIALS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from capture import open_core,pad_button


def pose(t,stick=0):
    """Fixed-point camera controls evaluated independently of the ROM."""
    def wave(i):
        return round(math.sin(i*math.tau/1536)*256)
    a=min(max(t-480,0),192)
    az=2*min(t,672)-a*a*342//65536
    r=52*256+6*wave(t*3)
    yaw=az+504+3*t//8+wave(3*t)//8
    roll=wave(3*t)//64
    horizon=28+wave(2*t)//64
    alt=34+wave(t*3+384)//64
    beat=t%384
    lift=256-round(256*math.cos(math.tau*(beat-194)/128)) if 192<=beat<=324 else 0
    if t>=512:
        j=t-512
        r=52*256-j*j*38//256
        yaw=az+696+min(72,j//2)
        alt=38+j//16+lift//64
        horizon-=lift//256
        roll=roll*(256-j)//256
    else:
        alt+=lift//32
        horizon-=lift//128
    # Apply the recorded pad sample for this camera. The two-tick
    # prediction can read it before the currently visible input.
    gain=max(0,min(stick>>8,t-4,704-t))
    pitch=max(-gain,min(gain,((stick&255)^128)-128))
    if gain:
        r-=24*gain+8*pitch
        yaw+=gain+2*pitch
        alt=min(63,max(30,alt+(gain+2*pitch)//4))
        limit=8-abs(28-horizon)
        roll=min(limit,max(-limit,roll+pitch//8))
    x=128*256+r*wave(az+384)//256
    y=128*256+r*wave(az)//256
    return x//128,y//128,yaw%1536,roll,horizon,alt


class Projector:
    def __init__(self, build):
        table=(build/"trench.bin").read_bytes()
        offsets=dict(re.findall(r"trench_(\w+),trench_data\+(\d+)",
                                 (build/"trench_table.inc").read_text()))
        def words(name,shape,kind=">u2"):
            return np.frombuffer(table,kind,count=math.prod(shape),
                                 offset=int(offsets[name])).reshape(shape)
        self.reef=words("reef",(256,256))
        # Use the ROM's materials and distant skyline. Neither projected
        # heights nor ray directions are read from the cartridge.
        lut=words("lens",(4,EYE_ROWS,MATERIALS,len(DEPTH)),">u4").transpose(0,3,1,2)
        self.ink=lut[0,:,0,:]>>16
        self.far=words("city",(464,FOG_ROWS))

    def render(self,t,stick=0):
        x,y,yaw,roll,horizon,alt=pose(t,stick)
        assert 0<=EYE_BIAS-alt//4<EYE_ROWS-15
        cols=np.arange(80)
        a=yaw//4+cols-40
        direction=np.where(np.arange(len(DEPTH))<SHARED,
                           (a-(cols&1)+.5)[:,None],a[:,None])
        angle=direction*math.tau/384
        u=x//2+np.rint(np.round((x%2)*.5+np.cos(angle)*DEPTH,12)).astype(int)
        v=y//2+np.rint(np.round((y%2)*.5+np.sin(angle)*DEPTH,12)).astype(int)
        assert np.min([u,v])>=0 and np.max([u,v])<256
        block=self.reef[v,u].astype(int)
        surface=block//(4*len(DEPTH))
        height=surface//MATERIALS
        material=surface%MATERIALS
        tilt=np.rint((cols//2-19.5)*roll/19.5)
        z=np.rint((alt/4-height)*64/DEPTH).clip(-20,72)
        top=72-horizon+tilt[:,None]-z
        assert top.max()<=72 and top.max(1).min()>=72-FOG_ROWS

        # A brute-force depth test at every output position, including
        # terrain hidden by earlier encounters on the ray.
        y=np.arange(72)[None,:]
        hits=top[:,None,:]>y[:,:,None]
        nearest=hits.argmax(2)
        pixel=(cols[:,None],nearest)
        m=material[pixel]
        distance=np.asarray(DEPTH)[nearest]
        carved=(alt/4-height[pixel]<=2.25)&(distance<29)&(m>=2)&(m<=4)
        body=np.where(carved,(2*m-1)*0x1111-0x1000,self.ink[nearest,m])

        # Reconstruct the course of stone from its on-screen position.
        # The renderer encodes these choices in the store instructions.
        below=(top[pixel]-y-1).astype(int)
        span=np.rint(160/distance).astype(int)
        near=nearest<SHARED
        level=(below+np.where(near,span//4,0))%span
        side=cols[:,None]%2
        shade=(below>=6)&(level==1)
        window=(below>=6)&(level==2)
        pillar=(below>=6)&(level>=3)&(level<span-1)
        bright=(below==0)|(level==0)|(window&(side==0))|(pillar&(side==1))
        front=np.where(bright,body+0x1111,body)
        front=np.where(shade,0x1111,np.where(window&(side==1),0x5787,front))
        back=np.where(below==0,body|0x2222,body)
        band=(distance<=32)&(below>=6)
        back=np.where(band&(level==0),0x5787,np.where(band&shade,0x2222,back))
        colour=np.where(near,front,back)
        sky=self.far[yaw//4+cols[:,None],np.maximum(0,y+FOG_ROWS-72)]
        return np.where(hits.any(2),colour,sky)


def verify_picture(s):
    # At most 64 unseen pixels. Further scrolling would reveal the
    # patterns tucked inside the name tables.
    h=s[:56].view(np.int16)
    assert h.max()<=0 and h.min()>=-64
    sat=s[56:56+48*4].reshape(48,4)
    assert np.array_equal(sat[:,1]&127,np.arange(1,49)%48)
    width=((sat[:,1]>>10&3)+1)*8
    height=((sat[:,1]>>8&3)+1)*8
    dy=np.arange(224)[:,None]+128-(sat[:,0]&511)
    live=(dy>=0)&(dy<height)
    assert not np.any(live & ((sat[:,3]&511)==0))
    return int(live.sum(1).max()),int((live*width).sum(1).max())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--pal",action="store_true")
    p.add_argument("--core",default="genesis_plus_gx")
    p.add_argument("--solo",action="store_true",help="exercise live camera control")
    a=p.parse_args()
    model=Projector(a.folder)
    e=open_core(a.folder.resolve(),a.core,a.pal)
    history=[]
    counts=[]
    try:
        controls=set()
        for field in range(820):
            if a.solo:
                pad=(("B","Up"),("B",),("B","Down"),(),("B","Down"),("B","Up"),(),())
                e.hold([pad_button(a.core,k) for k in pad[(field//23)%8]])
            e.step()
            assert not e.get("fault") and not e.get("errors")
            if not e.get("on_screen"):
                if history:
                    break
                continue
            t=e.get("trench_check_time")
            if history and history[-1]==t:
                continue
            i=int(e._words[e.syms["trench_check_output"]//2+1])//2
            data=e._words[i:]
            pixels=data[:5760].reshape(2,40,72).transpose(1,0,2).reshape(80,72)
            stick=e.get("trench_check_stick") if "trench_check_stick" in e.syms else 0
            controls.add(stick)
            expected=model.render(t,stick)
            if not np.array_equal(pixels,expected):
                misses=np.argwhere(pixels!=expected)
                u,v=misses[0]
                raise ValueError(f"{t}: {len(misses)} differences, first at {u},{v} "
                                 f"got {pixels[u,v]:04x}, expected {expected[u,v]:04x}")
            counts.extend(verify_picture(data[5760+j*248:]) for j in (0,1))
            history.append(t)
        assert e.get("missed")==0
    finally:
        e.quit()
        e.session.cleanup()
    n,dots=np.max(counts,axis=0)
    print(f"{len(history)} terrain pictures to local tick {history[-1]}, "
          f"{len(history)*5760:,} packed samples match.")
    print(f"Peak sprites {n} per line and {dots} dots")
    if a.solo:
        assert {0,0x2000,0x2020,0x20e0}<=controls
        print(f"Checked {len(controls)} live control states.")
    assert len(history)>300 and history[-1]>750 and n<=20 and dots<=320


if __name__=="__main__":
    main()
