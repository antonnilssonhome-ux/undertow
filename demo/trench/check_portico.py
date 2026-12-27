"""Verify terrain VRAM, the scaled arch, tile streaming and sprite limits.

python -B demo/build.py --pair trench --sound --out out/temple-test
python -B demo/trench/check_portico.py out/temple-test
python -B demo/trench/check_portico.py out/temple-test --pal
"""
import argparse
import math
from pathlib import Path
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"demo"))
from capture import open_core
from check_sat import VDP, check_frame, walk
from check import Projector


def nibble(raw):
    a=np.frombuffer(raw,np.uint8)
    return np.stack((a>>4,a&15),axis=-1).ravel()


class Arch:
    def __init__(self,folder):
        rom=(folder/"Undertow.md").read_bytes()
        names={r[2]:int(r[0],16) for line in (folder/"symbol.txt").read_text().splitlines()
               if len(r:=line.split())==3}
        def part(name,length):
            return rom[names[name]:names[name]+length]
        # Decode the sprite originally seen 96 pixels high in Trench.
        a=nibble(part("trench_patterns",48*32)).reshape(3,4,4,8,8)
        self.head=np.pad(a.transpose(0,2,3,1,4).reshape(96,32)[:43],((0,0),(8,0)))
        p=part("portico",8*80+256+24*32)
        small=np.frombuffer(p[:640],np.uint8).reshape(8,80)[:,::2]&15
        self.shaft=small.repeat((1,1,3,2,7,6,7,5),axis=0)
        self.sill=p[640:896]
        self.inlay=nibble(p[896:]).reshape(24,64)
        self.reef=np.frombuffer(part("trench_page0",4096),">u2").reshape(32,64)
        self.back=part("trench_page1",4096)
        self.art=part("trench_patterns",287*32)
        front=128+4096+64*896+82*128
        city=part("temple_data",front+8192+4096+256+8*288)
        self.background=city[128:4224]
        self.labels=np.frombuffer(self.background,">u2").reshape(32,64)
        self.patterns=np.frombuffer(city[4224:4224+44*896],np.uint8).reshape(-1,32)
        self.coral=city[front:front+4096]
        self.fan=city[front+4096:front+8192]
        self.minnow=city[front+12288:front+12288+256]
        self.pupil=city[-8*288:]
        self.projector=Projector(folder)
        self.current=-1
        self.pictures=0

    def terrain(self,t,reg,ram):
        if t!=self.current:
            self.expected=self.projector.render(t)
            self.current=t
            self.pictures+=1
        page=(self.pictures-1)%2
        assert reg[2]==0x30+page*8 and reg[4]==6+page
        assert ram[0xc000:0xd000]==self.reef.tobytes() and ram[0xe000:0xf000]==self.back
        assert ram[1441*32:0xc000]+ram[0xd000:0xe000]+ram[0xf800:]==self.art
        start=(1+720*page)*32
        tile=np.frombuffer(ram,">u2",11520,start).reshape(40,72,4)
        # Two coloured runs alternate with one fully transparent row.
        pixels=tile[:,:,:2].transpose(0,2,1).reshape(80,72)
        assert not tile[:,:,2:].any(), (t,"opaque interlace")
        assert np.array_equal(pixels,self.expected), (t,"terrain projection")

    def relocate(self,ram,old):
        m=np.frombuffer(ram[0xc000:0xd000],">u2").reshape(32,64)
        tiles=np.frombuffer(ram,np.uint8).reshape(-1,32)
        visible=m[:28,:41]&2047
        original=self.reef[:28,:41]&2047
        assert np.array_equal(tiles[visible],old[original])

    def projected(self,s,r):
        # Project each *pixel* independently. No pair expansion, opcode
        # generation or duplicate-row optimisation from the 68000 path.
        u=np.arange(s.w)+s.x
        u=np.minimum(u,339-u)-170
        v=np.arange(s.h)
        cap=89-2*(r-18)
        if cap>0 and s.y<cap:
            src=self.head
            du=(18*256+r//2)//r
            x=40+(u*du+du//2)//256
            y=np.maximum(0,43+((s.y+v-cap)*du+du//2)//256)
        elif r<54:
            src=self.shaft
            du=(18*256+r//2)//r
            x=40+(u*du+du//2)//256
            y=31-v if s.tile&0x1000 else v
        else:
            src=self.inlay
            du=(54*256+r//2)//r
            x=104+(u*du+du//2)//256
            if cap>0:
                y=((31-v if s.tile&0x1000 else v)*3)//4
            else:
                # Reflect the longitudinal coordinate at each fold.
                a=(np.abs(2*(s.y+v-104)+1)-1)//2
                dv=(10368+r//2)//r
                y=np.abs(24*256-dv//2-np.minimum(a,127-a)*dv)//256
        assert 0<=x.min()<=x.max()<src.shape[1] and 0<=y.min()<=y.max()<src.shape[0]
        return src[np.ix_(y,x)]

    def layers(self,ram,old,r):
        m=np.frombuffer(ram[0xc000:0xd000],">u2").reshape(32,64)[:28,:41]
        # Independent circle root, in place of the integer edge walk.
        span=(4*r+1)//3
        use=np.zeros_like(m,dtype=bool)
        spring=89-2*(r-18)-4*r//18
        for x in range(m.shape[1]):
            d=abs(8*x+4-176)
            if d<=span:
                top=(spring-math.isqrt(span*span-d*d)+4)//8
                bottom=(120+3*(r-18)+4)//8
                use[max(0,top):bottom,x]=True
        previous=self.reef[:28,:41]|0x6000
        previous[10:,20:]+=512
        assert np.array_equal(m,np.where(use,self.labels[:28,:41],previous))
        tiles=np.frombuffer(ram,np.uint8).reshape(-1,32)
        ids=m[use]&2047
        assert np.array_equal(tiles[ids],self.patterns[ids-1])
        retained=~use
        ids=m[retained]&2047
        before=self.reef[:28,:41][retained]&2047
        assert np.array_equal(tiles[ids],old[before]), (r,"old terrain")

    def city(self,reg,ram,age):
        assert reg[4]==7 and reg[2]==(0x38 if age<3 else 0x30)
        assert ram[0xe000:0xf000]==self.background
        assert np.array_equal(np.frombuffer(ram[32:32+44*896],np.uint8),self.patterns.ravel())
        if age>=1:
            assert ram[0xd000:0xe000]==self.fan
        if age>=2:
            assert ram[32*1444:32*1452]==self.minnow
            assert ram[32*1452:32*1524]==self.pupil
        if age>=3:
            assert ram[0xc000:0xd000]==self.coral


def inspect(folder,pal):
    model=Arch(folder)
    e=open_core(folder,"picodrive",pal)
    state=VDP(e)
    frames=total=arrival=0
    peak=[]
    try:
        for i in range(12500):
            e.step()
            assert not e.get("errors") and not e.get("fault") and not e.get("missed")
            if not e.get("on_screen"): continue
            t=e.get("shown")
            entry=e.get("entry_time")
            if not ((entry==7680 and frames) or entry==6912): continue
            reg,vram,mirror=state.read()
            summary=check_frame(reg,vram,mirror)
            assert not any(summary[k] for k in ("error","excess","lost","changed"))
            peak.append([summary[k] for k in ("links","sprites","dots")])
            ram=np.frombuffer(vram,"<u2").astype(">u2").tobytes()
            if entry==7680:
                assert t==0 and arrival==(5 if pal else 7)
                model.city(reg,ram,arrival)
                break
            if t<=720:
                model.terrain(t,reg,ram)
                if reg[2]==0x30:
                    old=np.frombuffer(ram,np.uint8).reshape(-1,32)
                continue
            if t<728:
                model.relocate(ram,old)
                continue
            r=18+(t-728)**2//8
            if t<761:
                assert reg[2]==0x30 and reg[4]==6
                assert ram[1400*32:1408*32]==model.sill
                model.layers(ram,old,r)
            else:
                model.city(reg,ram,arrival)
                arrival+=1
            sprites,error=walk(vram[0xf000:0xf280],mirror)
            assert not error
            for s in sprites:
                tile=s.tile&2047
                if not 1233<=tile<1400: continue
                data=nibble(ram[32*tile:32*tile+s.w*s.h//2])
                actual=data.reshape(s.w//8,s.h//8,8,8).transpose(1,2,0,3).reshape(s.h,s.w)
                if s.tile&0x0800: actual=actual[:,::-1]
                if s.tile&0x1000: actual=actual[::-1]
                ref=model.projected(s,r)
                assert np.array_equal(actual,ref),(t,s,np.argwhere(actual!=ref)[0])
                total+=actual.size
            frames+=1
        else:
            raise RuntimeError("No direct Trench to Temple handoff")
    finally:
        e.quit()
        e.session.cleanup()
    # Pair this with the per-pixel comparisons above so that an entire
    # dropped band, including offscreen rows, also trips the test.
    assert (frames,total)==((33,674048) if pal else (40,804480))
    assert model.pictures==(301 if pal else 361)
    print(f"{model.pictures} terrain pictures, {model.pictures*5760:,} packed samples match.")
    print(f"{frames} fields, {total:,} projected sprite samples match.")
    links,slots,dots=np.max(peak,axis=0)
    print(f"Peak chain {links}, peak row {slots} sprites and {dots} dots")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--pal",action="store_true")
    opt=parser.parse_args()
    inspect(opt.folder.resolve(),opt.pal)
