"""Verify the live Flight gate using a paired or complete PicoDrive run.

The reference has unlimited tile storage. Sample the untouched art banks
on the two sides of the metal ring, then compare with the actual VDP
patterns, map cells, flip bits and line scrolls at every display pixel.
"""
import argparse
import ctypes
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from capture import open_core


def decode(words):
    pairs=words.astype(">u2").view(np.uint8)
    return np.stack((pairs>>4,pairs&15),axis=-1).reshape(-1,8,8)


def sample(tiles,table,x,y):
    cell=table[y>>3,x>>3]
    px=(x&7)^((cell>>11&1)*7)
    py=(y&7)^((cell>>12&1)*7)
    ink=tiles[cell&2047,py,px]
    return np.where(ink,ink|(cell>>9&48),0)


def check(folder,pal):
    rom=(folder/"Undertow.md").read_bytes()
    syms={w[2]:int(w[0],16) for line in (folder/"symbol.txt").read_text().splitlines()
          if len(w:=line.split())==3}
    if "inlet_widen" not in syms:
        raise ValueError("Build with --pair flight --sound or include LINK_GEOMETRY=1")

    def words(name,offset,count):
        return np.frombuffer(rom,">u2",count,syms[name]+offset)

    gate=words("art_gate",128,2048).reshape(32,64)
    sky=words("art_bay",128,1024).reshape(16,64)
    harbor=np.zeros((2048,8,8),np.uint8)
    for name in ("art_gate","art_bay"):
        start,size=map(int,words(name,4224,2))
        harbor[start:start+size//32]=decode(words(name,4228,size//2))
    city=words("ray_city",831*32,2048).reshape(32,64)
    submerged=np.zeros_like(harbor)
    for dst,src,n in ((609,0,671),(1392,671,144),(1648,815,16)):
        submerged[dst:dst+n]=decode(words("ray_city",src*32,n*16))
    sine=words("sin256",0,256).astype(np.int16).astype(int)
    y,x=np.mgrid[:224,:320]
    phases=[]
    emu=open_core(folder,"picodrive",pal)
    try:
        addr=emu.core.retro_get_memory_data(3)
        if not addr or emu.core.retro_get_memory_size(3)!=65536:
            raise RuntimeError("Missing PicoDrive VRAM view")
        ram=emu._words
        vram=np.ctypeslib.as_array((ctypes.c_uint16*32768).from_address(addr))
        for _ in range(12500):
            emu.step()
            entry=emu.get("entry_time")
            t=emu.get("shown")
            if phases and (not emu.get("on_screen") or emu.get("missed")):
                raise RuntimeError(f"Display or timing failure at {entry}+{t}")
            if phases and entry==1536:
                for dst,src,n in ((609,0,671),(1392,671,144),(1648,815,16)):
                    assert np.array_equal(vram[dst*16:(dst+n)*16],words("ray_city",src*32,n*16))
                assert np.array_equal(vram[0xe000//2:0xf000//2].reshape(32,64),city)
                break
            if entry!=768 or not 744<=t<=760:
                continue
            phases.append(t)
            tiles=decode(vram)
            a=vram[0xc000//2:0xd000//2].reshape(32,64)
            b=vram[0xe000//2:].reshape(64,64)
            start=int(ram[emu.syms["scan_data"]//2+1])//2
            va,vb=ram[start:start+448].reshape(224,2).view(np.int16).astype(int).T
            ha,hb=vram[0xf400//2:0xf780//2].reshape(224,2).view(np.int16).astype(int).T
            ax,bx=(x-ha[:,None])&511,(x-hb[:,None])&511
            ay,by=(y+va[:,None])&255,(y+vb[:,None])&511
            r=2220//(56-min(47,(t-744)*3))
            eye=107+(sine[t*2&255]>>5)
            assert np.array_equal(ay,np.sqrt(np.maximum(0,r*r-(y-eye)**2)).astype(int))
            metal=sample(harbor,gate,ax,ay)
            assert np.array_equal(metal,sample(tiles,a,ax,ay))
            inside=(ax>=256-ay)&(ax<256+ay)
            surface=sample(harbor,sky,bx,np.where(y<100,28+y,227-y))
            water=sample(submerged,(city&0x1fff)|0x4000,bx,y+12)
            rear=sample(tiles,b,bx,by)
            mismatch=(metal==0)&(rear!=np.where(inside,water,surface))
            if mismatch.any():
                row,col=np.argwhere(mismatch)[0]
                raise RuntimeError(f"t={t}, {mismatch.sum()} wrong pixels from ({col},{row})")
        else:
            raise RuntimeError("No handoff observed")
        assert phases==[t for t in range(744,761) if not pal or t%6!=5],phases
        print("PAL" if pal else "NTSC",len(phases),"phases,",
              f"{len(phases)*320*224:,} pixels, city banks and name table intact")
    finally:
        emu.quit()
        emu.session.cleanup()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    for pal in (False,True):
        check(args.folder.resolve(),pal)
