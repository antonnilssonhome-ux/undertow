"""Verify the live vertical join, sprite scaling and rotating globe.

python demo/build.py --pair daybreak --sound --out out/check-orbit
python demo/daybreak/check_orbit.py out/check-orbit
"""
import argparse
import json
import math
from pathlib import Path
import re
import sys

import numpy as np

DEMO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(DEMO))
from check_sat import VDP, open_core, walk


def resources(folder):
    data=(folder/"daybreak.bin").read_bytes()
    offsets=dict(re.findall(r"day_(\w+),daybreak_data\+(\d+)",
                            (folder/"daybreak.inc").read_text()))
    def day(name,count,dtype):
        return np.frombuffer(data,dtype,count,int(offsets[name]))
    nu=day("sky",48*64,">u2").reshape(-1,64)
    stars=day("stars",48*64,">u2").reshape(-1,64)
    clouds=day("cloud",896*32,"u1").reshape(-1,32)
    source=day("sprites",247*32,"u1").reshape(-1,32)
    return nu,stars,clouds,source


def fold(vram,res):
    names,stars,clouds,source=res
    expected=names[:32,12:55]
    ids=np.frombuffer(vram,">u2",2048,0xf000).reshape(-1,64)[:,:43]
    assert np.array_equal(expected&0xf800,ids&0xf800)
    assert np.all(((ids&2047)>=847)&((ids&2047)<1036))
    actual=np.frombuffer(vram,"u1").reshape(-1,32)[ids&2047]
    assert np.array_equal(actual,clouds[(expected&2047)-512])
    a=np.frombuffer(vram,">u2",2048,0xd000).reshape(-1,64)
    rotated=np.roll(stars[:32],-47,axis=1)
    assert np.array_equal(a,np.where(rotated,rotated+2,0))
    assert vram[172*32:176*32]==source[169:173].tobytes()
    return np.unique(ids&2047).size


def glider(raw,t):
    # Compose the right wing and body directly from Daybreak's sprites.
    # The left wing is reflected by the VDP.
    bits=np.stack((raw>>4,raw&15),axis=-1).reshape(-1,8,8)
    j=4+(round(256*math.cos(3*t*math.tau/256))>>6)
    wing=bits[j*12:j*12+12].reshape(4,3,8,8).transpose(1,2,0,3).reshape(24,32)
    body=bits[112:116].reshape(32,8)
    image=np.zeros((40,40),np.uint8)
    image[4:28,6:38]=wing
    np.copyto(image[:32,:8],body,where=body!=0)
    image[28:40,0]=4
    image[39,0]=13
    r=1+(96-t)**2*39//9216
    width=((r+7)//8)*8
    step=40*256//r
    where=(np.arange(r)*step+step//2)//256
    scaled=np.zeros((width,width),np.uint8)
    scaled[:r,:r]=image[np.ix_(where,where)]
    tiles=scaled.reshape(width//8,8,width//8,8).transpose(2,0,1,3)
    linear=tiles[:,:4].reshape(-1,8,8)
    if width==40:
        assert not tiles[1:,4].any()
        linear=np.concatenate([linear,tiles[:1,4]])
    return ((linear[:,:,::2]<<4)|linear[:,:,1::2]).tobytes()


def sampler():
    # Decode the scatter addresses once. The only other instructions
    # in the generated sampler are zero fills in unlit or obscured areas.
    code=np.frombuffer((DEMO/"assets/geography.68k").read_bytes(),">u2")
    tex=np.frombuffer((DEMO/"assets/geography.tex").read_bytes(),"u1")
    item=iter(map(int,code))
    addr=[]
    zeros={0x12c0:1,0x32c0:2,0x22c0:4}
    for op in item:
        if op in zeros:
            addr.extend([-1]*zeros[op])
        else:
            bank=[0,2,3,4,5,6].index(op-0x12e8)
            addr.append(bank*65536+(next(item)^32768))
    index=np.asarray(addr)
    assert index.max()+384<=len(tex)
    return lambda t:np.where(index<0,0,tex[index+t]).tobytes()


def check_signature(t,raw,mirror,vram):
    sprites,error=walk(raw[0xf000:0xf280],mirror)
    assert not error,error
    letters=[s for s in sprites if s.y==202 and s.w==s.h==8]
    assert len(letters)==min(5,1+(t-576)//7),t
    # Read the five characters in their actual screen order, including case.
    expected=(
        (17,17,17,17,17,17,14),
        (0,0,22,25,17,17,17),
        (1,1,13,19,17,17,15),
        (0,0,14,1,15,17,15),
        (14,17,16,16,16,17,14))
    for i,s in enumerate(sorted(letters,key=lambda s:s.x)):
        assert s.x==133+12*i and (s.tile&0xf800)==0xe000
        p=(s.tile&2047)*32
        tile=np.frombuffer(vram,np.uint8,32,p)
        mask=np.stack((tile>>4,tile&15),axis=1).reshape(8,8)!=0
        assert not mask[7].any() and not mask[:,[0,6,7]].any()
        assert tuple(mask[:7,1:6]@[16,8,4,2,1])==expected[i],(t,"UndaC"[i])


def check(folder,pal):
    parts=json.loads((folder/"program.json").read_text())
    assert [p[1] for p in parts]==["daybreak","coda"] and not parts[0][3]
    res=resources(folder)
    asset=(DEMO/"assets/orbit.bin").read_bytes()
    sample=sampler()
    e=open_core(folder,"picodrive",pal)
    scaled=samples=sky=0
    try:
        vdp=VDP(e)
        for _ in range(1500):
            e.step()
            assert not e.get("fault") and not e.get("missed") and not e.get("errors")
            t=e.get("shown")
            if not e.get("on_screen") or (not e.get("scene") and t<755):
                continue
            reg,data,mirror=vdp.read()
            vram=np.frombuffer(data,"<u2").byteswap().tobytes()
            if not e.get("scene"):
                sky=fold(vram,res)
                continue
            if t<96:
                assert reg[16]==0x11 and reg[5]==0x4e
                assert np.array_equal(np.frombuffer(vram,">u2",1920,0xe000),
                                      np.frombuffer(asset,">u2",1920,132))
                assert vram[0xc000:0xd000]==asset[4228:8324]
                if t:
                    assert vram[0xa000:0xc000]==asset[8324:16516]
            else:
                assert reg[16]==1 and reg[5]==0x78
            if t<72:
                picture=glider(res[3],t)
                assert vram[1036*32:1036*32+len(picture)]==picture,t
                scaled+=len(picture)*2
            if 42<=t<=180:
                surface=sample(t)
                assert vram[32:32+len(surface)]==surface,t
                samples+=len(surface)
            if t==180:
                # Wordmark, five signature letters, moon, flares and shadow.
                count=8*32+5+9+32+32
                assert vram[880*32:(880+count)*32]==asset[16516:16516+count*32]
            if t>=576:
                check_signature(t,data,mirror,vram)
                if t>=624:
                    break
        else:
            raise RuntimeError("Coda not reached")
    finally:
        e.quit()
        e.session.cleanup()
    assert sky and scaled and samples
    print(f"{sky} sky patterns, {scaled:,} scaled glider pixels and {samples:,} globe bytes verified.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--pal",action="store_true")
    a=parser.parse_args()
    check(a.folder.resolve(),a.pal)
