"""Verify an isolated Reactor ROM against its mathematical surface model.

The emulator supplies the live coefficients, notes, map and sprite list.
Rebuild all three coordinates and the entire name table independently of
the assembly code, then check every write against the projection bounds.
"""
import argparse
from functools import lru_cache
import math
from pathlib import Path
import struct
import sys
import numpy as np
import generate as gen

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from capture import open_core, pad_script


# Word offsets within the Machine structure in reactor.c.
MAP=8*64
COORD=44*64
ROWS=COORD+3*(gen.COUNT+4)
NOTES=ROWS+3*5+2
TICK=NOTES+5*5
SAT=TICK+3
STAR=SAT+29*4+1
HALF=gen.COUNT//2
SAMPLES=np.r_[1:HALF+1,HALF+3:gen.COUNT+3]
ANGLE=np.arange(gen.COUNT)*math.tau/gen.COUNT


def project(t,ram):
    a=ANGLE
    sign=np.where(a<math.pi,1,-1)
    sin,cos=np.sin,np.cos
    form=t//192
    harmonics=np.stack((
        (sin(a),cos(a),sin(2*a),cos(2*a),sin(3*a)),
        (sign,sin(2*a),cos(2*a),sign*cos(2*a),sign*sin(6*a)),
        (sin(a),cos(a),sin(4*a),cos(4*a),sin(5*a)),
        (sin(a),cos(a),sin(3*a),cos(3*a),a*0)
    )[form],axis=1)
    rows=ram[ROWS:ROWS+15].view(np.int16).astype(int).reshape(3,5)
    position=[]
    for axis,row in enumerate(rows):
        if form==3 and axis==1:
            i=np.arange(HALF)
            if row[0]:
                y=np.rint(cos(a[:HALF])*128*row[0]).astype(int)
                y=(y+(row[1]&65535)+i*row[2])//256
            else:
                y=7+9*i
            z=np.tile(y,2)
        else:
            assert np.all((row&1)==0) and max(abs(row))<=216,(t,axis,row)
            values=np.rint(128*harmonics*row).sum(axis=1).astype(int)
            z=(values+128)//256
            assert min(z)>=-128 and max(z)<=127,(t,axis,z)
            if axis!=2:
                z+=128
        position.append(z)
    points=np.stack(position,axis=1)
    current=ram[COORD:ROWS].reshape(3,-1)[:,SAMPLES].T
    assert np.array_equal((points&255)*4,current),("projection",t)

    path=points.reshape(2 if form&1 else 1,-1,3)
    before=np.roll(path,1,axis=1)
    after=np.roll(path,-1,axis=1)
    if form==3:
        before[:,0]=2*path[:,0]-path[:,1]
        after[:,-1]=2*path[:,-1]-path[:,-2]
    tangents=((after-before)//2).reshape(-1,3)[:,:2]
    assert tangents.min()>=-32 and tangents.max()<32,t
    assert np.all(tangents[:,1]!=30),t
    if 600<=t<744:
        assert np.all(tangents[:,1]==9),t
    return points,tangents


@lru_cache(None)
def strokes(direction,x,y,band,lengths=gen.LENGTHS):
    core,extra=gen.stamp(direction,x,y)
    cells=list(zip(core,(-130,-128,-2,0)))
    cells.extend((word,addr) for s,word,addr in extra if s<lengths[band])
    return [(word,((addr+64)%128-64)//2,(addr+64)//128) for word,addr in cells]


def verify_map(t,ram,assets):
    points,tangents=project(t,ram)
    field,wire,opening=assets
    result=np.zeros((28,64),dtype=np.int32)
    result[:,32:]=field
    # One surface sorted by name word, then one sorted by distance.
    single=t>=744 or ram[STAR]>0
    star=ram[STAR]==2
    assert not ram[STAR] or t//192==2,("star flag",t)
    nearest=np.full((28,32),1000)
    path=points.reshape(2 if (t//192)&1 else 1,-1,3)
    outward=(2*path-np.roll(path,1,1)-np.roll(path,-1,1)).reshape(-1,3)
    if t>=576:
        outward[[0,HALF-1,HALF,2*HALF-1]]=0
    for i,((x,y,z),(u,v)) in enumerate(zip(points.tolist(),tangents.tolist())):
        speed=math.hypot(u,v)
        band=sum(speed>=b for b in gen.SPEED_BINS)
        angle=round(math.atan2(-u,v)*gen.BINS/math.pi)%gen.BINS
        if speed<4:
            angle=gen.BINS
        elif speed<8.6 and not star:
            axis=int(abs(u)>abs(v))
            turn=outward[i,axis]
            if abs(turn)>=2:
                # Choose the normal in the same half-plane as the bend.
                a=math.atan2(-u,v)
                if turn*(-u if axis else v)<0:
                    a+=math.pi
                angle=gen.BINS+3+round(a*8/math.pi)%16
        if 600<=t<744 and abs(u)<=gen.FOLD_SPEED:
            angle=gen.BINS+1+int(x>=128)
        depth=0 if z>=0 or single else 32
        level=1+int(z>=-30)+int(z>=30)
        if (t//192)&1 and t<744:
            level=1+int(z>=-42) if i<HALF else 3
        lengths=gen.STAR_LENGTHS if star else gen.LENGTHS
        for word,dx,dy in strokes(angle,x&7,y&7,band,lengths):
            col=(x+4)//8+dx
            row=(y+4)//8+dy-2
            assert 0<=col<32 and -8<=row<36,("surface overrun",t,i,col,row)
            if 0<=row<28:
                code=(word+32768+8192*level)&65535
                if star:
                    # The first of the nearest samples keeps the cell.
                    reach=round(math.hypot(col*8+4-x,(row+2)*8+4-y))
                    if reach<nearest[row,col]:
                        nearest[row,col]=reach
                        result[row,col]=code
                    continue
                result[row,col+depth]=max(code,result[row,col+depth])
    for side in range(2):
        note=NOTES+5*(1+2*side)
        age=int(ram[note+1])
        if age<6 and ram[note+3]:
            variant=(age%2 if age<4 else 2)*2+side
            start=32+18*side
            strip=result[13:15,start:start+14]
            np.copyto(strip,wire[variant],where=strip<0x2000)
    if t>=744:
        width=min(8,2+2*((t-744)//4))
        result[:,48-width:48+width]=opening[:,8-width:8+width]
    actual=ram[MAP:MAP+28*64].reshape(28,64)
    assert np.array_equal(result,actual),("map",t,np.argwhere(result!=actual)[:5])


def verify_sprites(t,ram,tiles):
    y,link,texture,x=ram[SAT:SAT+29*4].reshape(29,4).astype(int).T
    assert np.array_equal(link&127,np.r_[1:29,0]),("sprite links",t)
    w=((link>>10)&3)+1
    h=((link>>8)&3)+1
    start=texture&2047
    end=start+w*h
    assert np.all(((start>0)&(end<=tiles+1))|((start>=1664)&(end<=1812))),t
    dy=np.arange(224)+128-y[:,None]
    present=(dy>=0)&(dy<8*h[:,None])
    count=int(present.sum(axis=0).max())
    pixels=int((present*w[:,None]*8).sum(axis=0).max())
    assert count<=20 and pixels<=320 and min(x)>0,("sprite limit",t,count,pixels)
    return count,pixels


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("--pal",action="store_true")
    parser.add_argument("--pad",default="",help="buttons by physical frame as in capture.py")
    args=parser.parse_args()
    out=args.out.resolve()
    assets=[np.fromfile(out/("rx_"+s+".bin"),dtype=">u2").reshape(shape)
            for s,shape in (("field",(28,32)),("wire",(6,2,14)),("aperture",(28,16)))]
    tiles=(out/"rx_tiles.bin").stat().st_size//32
    pitch=np.zeros((768,5),dtype=int)
    for tick,lane,n,length in struct.iter_unpack(">HHBB",(out/"rx_notes.bin").read_bytes()):
        pitch[tick:,lane]=n
    flight=np.cumsum(pitch+12,axis=0)
    flight=(flight-flight[0])&65535
    emu=open_core(out,pal=args.pal)
    controls=pad_script("genesis_plus_gx",args.pad)
    first=emu.syms["work"]//2
    previous=-1
    frames=lamps=pixels=stars=0
    try:
        for _ in range(830):
            emu.hold(controls.get(emu.get("presents"),[]))
            emu.step()
            if frames>1 and not emu.get("on_screen"):
                break
            if emu.get("setup"):
                continue
            assert emu.get("scene_start")==9216,"Build with --only reactor"
            assert not emu.get("missed") and not emu.get("errors") and not emu.get("fault"),previous
            ram=emu._words[first:first+STAR+1]
            t=int(ram[TICK])
            if t==previous:
                continue
            assert previous<t<=previous+(2 if args.pal else 1),(previous,t)
            assert np.array_equal(ram[NOTES+4:TICK:5],flight[t]),("charge phase",t)
            verify_map(t,ram,assets)
            stars+=int(ram[STAR]==2)
            n,w=verify_sprites(t,ram,tiles)
            lamps=max(lamps,n)
            pixels=max(pixels,w)
            previous=t
            frames+=1
        assert previous>=756,"Incomplete run"
    finally:
        emu.quit()
        emu.session.cleanup()
    print(f"Matched {frames} complete maps and projections through tick {previous}.")
    print(f"The nearest sample kept every cell in {stars} of them.")
    print(f"Scanline maxima of {lamps} sprites and {pixels} sprite pixels.")


if __name__=="__main__":
    main()
