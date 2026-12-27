"""Verify the sunset, moving reflection and highway in a linked cartridge.

Run on the directory from build.py --pair horizon --sound, or the full
show. The checks read the RAM scrolls and PicoDrive VRAM after VBlank.
They do not require a modified ROM or use the core's video callback.
"""
import argparse
import ctypes
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from capture import open_core


def sources(t,sine):
    """Direct projection, independent of the two incremental arc routines."""
    dt=max(t-713,0)
    top=max(136-4*dt,0)
    bottom=min(136+3*dt,224)
    horizon=136-(29*dt+27)//54
    r=46 if t<696 else 46+3*(t-696)//2 if t<732 else min(5500//(787-t),255)
    eye=125+(682-t)**2//8 if t<682 else 125-dt//3
    y=np.arange(224)
    k=y-136
    mirror=y-3-k*5//2+(sine[(k*121-k*k//3-7*t)&255]>>7)
    a=np.where(y>=bottom,mirror,y)
    arc=np.sqrt(np.maximum(0,r*r-(a-eye)**2)).astype(int)
    pan=sine[(t>>1)&255]>>5
    mix=min(dt,32)
    drift=sine[(2*t+160)&255]
    bend=((drift>>3)*mix)>>5
    lane=((pan-1)*(32-mix)+(sine[2*t&255]>>4)*mix)>>5
    tilt=sine[(2*t+80)&255]*(min(mix,768-t)>>1)>>8
    center=lane+(bend*min(r,108)>>8)
    deep=sine[(k*37-k*k//6+3*t)&255]>>np.select((k<22,k<51),(7,6),default=5)
    crest=sine[(k*121-k*k//3-7*t)&255]>>np.where(k<22,7,6)
    ripple=np.where(y>=bottom,deep+crest,0)
    metal=center-96+((a-eye)*tilt>>7)+ripple
    # Refraction moves pixels between the two landscapes on two
    # narrow crests. The metal bends horizontally but keeps its chord.
    sample=y.copy()
    slip=np.zeros_like(y)
    if t>=716 and top:
        rows=np.arange(9,-9,-1)
        shifts=np.array([0,0,0,1,2,3,3,-2,2,-3,-3,-2,-1,0,0,0,0,0])
        sweep=np.array([1,2,4,7,9,8,3,-7,-11,14,10,7,4,1,-2,-3,-2,-1])
        for edge,side,active in ((top,-1,top>=9),(bottom-1,1,bottom<=215)):
            if active:
                pos=edge+side*rows
                sample[pos]+=side*shifts
                slip[pos]=side*sweep
                metal[pos]+=side*np.trunc(sweep/4).astype(int)
    old=(sample<top)|(sample>=bottom)
    sunset=a[sample]
    d=y-horizon
    bank=np.where(d>=0,(65520//np.maximum(d+1,1)-t*32)&256,0)
    night=(128+d+bank)[sample]
    bank_pan=(sine[(t+7)&255]*27>>8)-96
    velocity=(drift>>2)-(sine[2*t&255]>>2)
    track=np.where(d<0,bank_pan,lane-96+(d*velocity>>7))
    rear=np.where(old,pan-32+ripple[sample],track[sample])+slip
    return arc,np.where(old,sunset-(16 if t>=696 else 0),night)&511,old,metal,rear


def check(folder,pal):
    rom=(folder/"Undertow.md").read_bytes()
    syms={w[2]:int(w[0],16) for line in (folder/"symbol.txt").read_text().splitlines()
          if len(w:=line.split())==3}
    if "halo_edges" not in syms:
        raise ValueError("Build with --pair horizon --sound or include LINK_FLIGHT=1")

    def words(name,offset,count):
        return np.frombuffer(rom,">u2",count,syms[name]+offset)

    def plate(name,bank):
        tile,n=map(int,words(name,4224,2))
        bank[tile:tile+n//32]=words(name,4228,n//2).reshape(-1,16)
        return words(name,128,2048).reshape(32,64)

    bank=np.zeros((2048,16),">u2")
    gate=plate("art_gate",bank)
    night=np.zeros((64,64),">u2")
    night[:32]=plate("art_bay",bank)
    night[48:]=words("art_bay",4228+869*32,1024).reshape(16,64)
    bank[1014:1510]=words("buoys",0,496*16).reshape(-1,16)
    bank[1510:1520]=words("lights",0,160).reshape(-1,16)
    bank[1523:1529]=bank[1510:1516]
    bank[1940:1952]=words("spray",0,12*16).reshape(-1,16)
    day=np.zeros_like(bank)
    sky=plate("art_horizon",day)[:17]
    # Rebuild twilight in the original tile order. Variants of the same
    # tile must not require different translations in different cells.
    pairs=day.view(np.uint8)
    dusk=np.zeros_like(day)
    fall=np.frombuffer(rom,np.uint8,48,syms["fall"]).reshape(3,16)
    code=sky[:,:48]>>13&3
    indices=sky[:,:48]&2047
    src=pairs[indices]
    dusk.view(np.uint8)[indices]=(fall[code[:,:,None],src>>4]<<4)|fall[code[:,:,None],src&15]
    assert set(map(int,indices.flat))==set(range(1,754))
    for i in range(1,754):
        assert len(np.unique(code[indices==i]))==1
    twilight=(sky&0x1fff)|np.array([0,2,1])[sky>>13&3]<<13
    sine=words("sin256",0,256).astype(np.int16).astype(int)
    emu=open_core(folder,"picodrive",pal)
    phases=[]
    try:
        addr=emu.core.retro_get_memory_data(3)
        if not addr or emu.core.retro_get_memory_size(3)!=65536:
            raise RuntimeError("Missing PicoDrive VRAM view")
        ram=emu._words
        vram=np.ctypeslib.as_array((ctypes.c_uint16*32768).from_address(addr))
        tiles=vram.reshape(2048,16)
        a=vram[0xc000//2:0xd000//2].reshape(32,64)
        b=vram[0xe000//2:].reshape(64,64)
        for _ in range(12500):
            emu.step()
            entry=emu.get("entry_time")
            t=emu.get("shown")
            if phases and (not emu.get("on_screen") or emu.get("missed")):
                raise RuntimeError(f"Display or timing failure at {entry}+{t}")
            if phases and entry==768:
                assert np.array_equal(a,gate)
                assert np.array_equal(b[:32],night[:32])
                assert np.array_equal(b[48:],night[48:])
                # 1013 is an unreferenced gap between the gate and buoys.
                assert np.array_equal(tiles[:1013],bank[:1013])
                assert np.array_equal(tiles[1014:1520],bank[1014:1520])
                break
            if entry or t<660:
                continue
            phases.append(t)
            arc,back,old,metal,rear=sources(t,sine)
            start=int(ram[emu.syms["scan_data"]//2+1])//2
            v=ram[start:start+448].reshape(224,2).view(np.int16).astype(int)
            h=vram[0xf400//2:0xf780//2].reshape(224,2).view(np.int16).astype(int)
            assert np.array_equal((v+np.arange(224)[:,None])&511,
                                  np.stack((arc,back),axis=1)),f"Vertical scroll at {t}"
            assert np.array_equal(h,np.stack((metal,rear),axis=1)),f"Horizontal scroll at {t}"
            assert np.array_equal(a,gate) and np.array_equal(tiles[870:1013],bank[870:1013])
            # Compare the complete pattern under each touched span.
            # VRAM relabelling may change indices, never ink or attributes.
            x=(-h[:,1,None]+np.r_[0:320:8,319])//8&63
            cells=b[back[:,None]>>3,x]
            for name,mask,rows,table,patterns in (
                ("dusk",old,(back+(16 if t>=696 else 0))&511,
                 twilight if t>=696 else sky,dusk if t>=696 else day),
                ("night",~old,back,night,bank)):
                expect=table[rows[mask,None]>>3,x[mask]]
                actual=cells[mask]
                if ((expect^actual)&0xf800).any() or not np.array_equal(
                        tiles[actual&2047],patterns[expect&2047]):
                    raise RuntimeError(f"{name} mismatch at {t}")
            sat=vram[0xf000//2:0xf280//2].reshape(80,4)
            slot=0
            for _ in range(80):
                y,link,cell,_=map(int,sat[slot])
                w,height=1+(link>>10&3),1+(link>>8&3)
                if 128-8*height<(y&511)<352:
                    first=cell&2047
                    end=first+w*height
                    assert np.array_equal(tiles[first:end],bank[first:end]),f"Sprite {slot} at {t}"
                slot=link&127
                if not slot:
                    break
            else:
                raise RuntimeError(f"Bad links at {t}")
        else:
            raise RuntimeError("No handoff observed")
        assert phases==[t for t in range(660,768) if not pal or t%6!=5],phases
        print("PAL" if pal else "NTSC",len(phases),"phases,",
              f"{len(phases)*224:,} scanlines, highway banks and maps intact")
    finally:
        emu.quit()
        emu.session.cleanup()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    for pal in (False,True):
        check(args.folder.resolve(),pal)
