"""Verify the linked FMV decoder against the original, unpermuted reel.

The CPU uses a reordered dictionary, streams its base patterns through holes
in the vortex and builds alternating detail banks. Compare the finished VDP
picture, including all attributes and both flips, with the original file.
Then rebuild the pieces lifted from the last frame for the Bloom transition.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import numpy as np

DEMO = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(DEMO))
from check_sat import VDP, open_core
from check_dma import require

REGULAR = 128
SMALL = REGULAR+1023*32
FREQUENT = SMALL+4096*8
DIRECTORY = FREQUENT+128*2
PACKETS = DIRECTORY+384*4


def unpack(data):
    return np.stack((data>>4, data&15),axis=-1)


def decode(reel, number):
    """Expand one encoded image into unflipped pixels with palette and priority."""
    table = np.frombuffer(reel, ">u4", 384, DIRECTORY)
    start, stop = (PACKETS + int(p) for p in table[number:number+2])
    count, size = struct.unpack_from(">HH", reel, start)
    refs = np.frombuffer(reel, ">u2", 3*count, start+4).reshape(-1,3)
    x,y,z = refs.T
    where = np.stack((x>>4, y>>4, 256*(x&15)+(z>>8), 256*(y&15)+(z&255)),axis=-1)
    book = np.frombuffer(reel, np.uint8, 4096*8, SMALL).reshape(4096,4,2)
    patterns = unpack(book[where]).reshape(count,2,2,4,4).transpose(0,1,3,2,4).reshape(count,8,8)
    base = unpack(np.frombuffer(reel,np.uint8,1023*32,REGULAR)).reshape(-1,8,8)
    commands = start+4+count*6
    words = commands+size
    hot = np.frombuffer(reel, ">u2", 128, FREQUENT)
    pool = iter(np.frombuffer(reel, ">u2", (stop-words)//2, words))
    cells = []
    detail = 0
    for v in reel[commands:words]:
        if len(cells)==1120:
            break
        if v<128:
            cells.append(int(hot[v]))
        elif v<144:
            cells.append((v-128)<<13 | 1024+detail)
            detail+=1
        elif v<192:
            cells.extend([next(pool)]*(v-143))
        else:
            cells.extend(next(pool) for _ in range(v-191))
    require(detail==count and len(cells)==1120 and next(pool,None) is None, ("Packet",number))
    ids=np.asarray(cells,dtype=int)
    require((ids&2047).min()>0, ("Empty tile",number))
    tiles=np.concatenate((base,patterns))[(ids&2047)-1]
    h,v=ids&2048!=0,ids&4096!=0
    tiles[h]=tiles[h,:,::-1]
    tiles[v]=tiles[v,::-1,:]
    return (tiles.astype(int) | ((ids>>13)<<4)[:,None,None]).reshape(28,40,8,8)


def screen(raw):
    """Read actual VRAM through the little-endian libretro memory interface."""
    cells=np.frombuffer(raw,"<u2",28*64,0xe000).reshape(-1,64)[:,:40].astype(int)
    # Reverse the two bytes of each 68000 word before extracting nibbles.
    vram=unpack(np.frombuffer(raw,np.uint8).reshape(-1,2)[:,::-1]).reshape(-1,8,8)
    x,y=np.meshgrid(np.arange(8),np.arange(8))
    tx=(x[None,None]^(7*((cells>>11)&1))[:,:,None,None])
    ty=(y[None,None]^(7*((cells>>12)&1))[:,:,None,None])
    return vram[(cells&2047)[:,:,None,None],ty,tx] | ((cells>>13)<<4)[:,:,None,None]


def strips(image,palette):
    """Remove dark ocean pixels and quantize once to a sprite palette."""
    x0=(16,16,14,13,12,11,11,14,15,15)
    widths=(2,2,3,4,5,6,6,4,3,3)
    intensity=np.asarray([1,5,9])
    ink=palette.reshape(-1)[image&63].astype(int)
    rgb=((ink[...,None]>>intensity)&7).astype(float)
    rgb[image<64]*=.51
    r,g,b=rgb.transpose(4,0,1,2,3)
    lum=.29*r+.58*g+.13*b
    p=np.rint(lum*1.17).clip(1,8)
    red=(r>g+1)&(r>b-.4)
    p[red]=8+np.rint(lum[red]*.75).clip(1,5)
    p[((r<.6)&(g<=1.05)&(b<=2.1))|(lum<.85)|((image&15)==0)]=0
    result=[]
    for row,(first,count) in enumerate(zip(x0,widths)):
        top=3+2*row
        for left in range(first,first+4*count,4):
            cut=p[top:top+2,left:left+4].astype(np.uint8).transpose(1,0,2,3)
            result.append(((cut[...,::2]<<4)|cut[...,1::2]).tobytes())
    return result


def inspect(folder,pal):
    reel=(DEMO/"assets/medusa.vq").read_bytes()
    color=np.frombuffer(reel,">u2",64)
    expected=307 if pal else 367
    last=None
    sequence=[]
    counts=[]
    piece=None
    gathering=0
    samples=0
    seen=set()
    emu=open_core(folder,"picodrive",pal)
    try:
        vdp=VDP(emu)
        for _ in range(12500):
            emu.step()
            require(not (emu.get("missed") or emu.get("fault") or emu.get("errors")), "Cartridge timing")
            if not emu.get("on_screen") or emu.get("entry_time")!=3072:
                if sequence:
                    break
                continue
            t=emu.get("shown")
            if t==last:
                continue
            last=t
            registers,raw,_=vdp.read()
            if piece is None:
                # The renderer asks for a two-field pose one refresh in
                # advance. Every fifth PAL refresh advances two score ticks.
                field=len(sequence)*2
                stamp=((field-1)*6//5+1 if pal else field) if field else 0
                require(t==stamp,("Camera cadence",t,stamp))
                number=min(367,t//2)
                reference=decode(reel,number)
                actual=screen(raw)
                mismatch=int(np.count_nonzero(actual!=reference))
                require(not mismatch,(t,number,mismatch,"FMV texels"))
                sequence.append(number)
                counts.append(int(np.count_nonzero(np.frombuffer(raw,"<u2",28*64,0xe000).reshape(28,64)[:,:40]&1024)))
                if t>=732:
                    piece=strips(reference,color)
            else:
                gathering+=1
                if gathering<8:
                    require(np.array_equal(screen(raw),reference), ("Gathering",t))
                    continue
                require(registers[5]==0x68, ("Sprite table",t))
                # The first 38 objects now hold the exposed strips, in VDP column order.
                vram=np.frombuffer(raw,"<u2").byteswap().tobytes()
                objects=np.frombuffer(vram,">u2",4*38,0xd000).reshape(38,4)
                for i,(y,size,tile,x) in enumerate(objects.tolist()):
                    if (y&511)<113 or (y&511)>=352:
                        continue
                    require(((size>>8)&15)==13 and tile&0x7800==0x6000, (i,t,"Strip attribute"))
                    offset=(tile&2047)*32
                    require(vram[offset:offset+256]==piece[i], (i,t,"Strip payload"))
                    seen.add(i)
                    samples+=512
    finally:
        emu.quit()
        emu.session.cleanup()
    require(len(sequence)==len(set(sequence))==expected and sequence[0]==0, "Missing film frames")
    require(sequence[-1]==(367 if pal else 366) and len(seen)==38, "Incomplete morph")
    return dict(pal=pal,camera_frames=len(sequence),last_index=sequence[-1],texels=71680*len(sequence),
                detail_range=[min(counts),max(counts)],pieces=len(seen),compared_sprite_texels=samples)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--json",type=Path)
    args=p.parse_args()
    folder=args.folder.resolve()
    reports=[]
    for pal in (False,True):
        reports.append(inspect(folder,pal))
        print(reports[-1],flush=True)
    require(sum(row["camera_frames"] for row in reports)==674,"Coverage")
    if args.json:
        data=dict(sha256=hashlib.sha256((folder/"Undertow.md").read_bytes()).hexdigest(),regions=reports)
        args.json.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
