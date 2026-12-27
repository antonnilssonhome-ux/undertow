"""Fit the opening optics and the closing potential field in VRAM together."""
import math
from pathlib import Path

import numpy as np


def settlement(kernel,top,bottom,patch):
    """Find the basis functions reachable by a five-light ring at any
    orientation. Only the resulting tile order goes into the cartridge."""
    used=set()
    wave=lambda k: round(256*math.sin(math.tau*k/256))
    for angle in range(256):
        field=np.zeros((30,40),np.uint16)
        for i in range(7):
            a=angle+148+51*(i-4)
            x=(56,271)[i] if i<2 else 164+wave(a+64)*31//256
            y=107 if i<2 else 107+wave(a)*31//256
            v=(y>>3)-4
            u=(x>>3)-5
            field[v:v+10,u:u+12]+=kernel[y&7,x&7]
        index=((field//2)+16384)&32767
        words=patch[(top[index[:28]]+bottom[index[1:29]])//2]
        y=np.nonzero(words)[0]
        assert y.min()>=4 and y.max()<=21
        used.update(np.unique(words&2047))
    used.discard(0)
    assert len(used)<=320
    return sorted(used)


def pack_bloom(out,blob):
    # This is the original Bloom atlas with a different set of addresses.
    # Keep every corner value, flip bit and palette of the original.
    source=Path(__file__).resolve().parents[1]/"assets"/"bloom.bin"
    payload=bytearray(source.read_bytes())
    data=np.frombuffer(payload,">u2")
    def read(*shape):
        nonlocal data
        n=math.prod(shape)
        result,data=data[:n],data[n:]
        return result.reshape(shape)
    read(64)
    kernel=read(8,8,10,12)
    top=read(32768)
    bottom=read(32768)
    patch=read(16384)
    tiles=read(1056,16)
    dye=read(64,48)
    read(64,16)
    assert read(1)[0]==378*32
    maps=read(64,64)
    assert data.size==1248*2+2*22+378*16
    active=settlement(kernel,top,bottom,patch)
    remaining=sorted(set(range(1,1057))-set(active))
    new_order=remaining[:384]+active+remaining[384:]
    slots=np.zeros(1057,np.uint16)
    slots[new_order]=np.arange(1,1057)
    tiles[:]=tiles[np.asarray(new_order)-1]
    patch[:]=(patch&0xf800)|slots[patch&2047]

    # The wire grid occupies the hidden margins of the display tables,
    # including the strip after sprite 40 and the end of the line table.
    assert np.max(maps[:32]&2047)==1231
    grid=maps[32:]
    ids=grid&2047
    active=ids!=0
    assert ids[active].min()>=1232 and ids.max()==1434
    room=np.r_[1451:1536,1648:1664,1674:1696,1724:1792,1555:1603:4]
    assert len(room)==203
    grid[active]=(grid[active]&0xf800)|room[ids[active]-1232]
    # Warm gold cools to the cyan of the main lens.
    pos=next(p for name,p,_,_ in blob.symbols if name=="optic_pal")
    silver=np.frombuffer(blob.payload,">u2",16,pos+64)
    rgb=lambda packed:(packed.astype(int)[:,None]>>np.array([1,5,9]))&7
    before=rgb(dye[63,32:48])
    after=rgb(silver)
    q=np.arange(1,17)[:,None,None]/16
    dissolve=np.clip(np.rint(before+(after-before)*q+1.8*np.sin(math.pi*q)),0,7)
    colors=dissolve.astype(int)@[2,32,512]
    r,x=np.mgrid[0:16,0:8]
    h=np.rint(np.sqrt(np.maximum(0,(r/2)**2-(x+.5)**2)))
    assert h.max()==7
    packed=bytes(payload)+colors.astype(">u2").tobytes()+h.astype(np.uint8).tobytes()
    path=out/"bloom_link.bin"
    if not path.exists() or path.read_bytes()!=packed:
        path.write_bytes(packed)


def arrange_reef(blob):
    """Send the far right of the skyline on the first two flying frames."""
    offsets={n:(pos,size) for n,pos,size,_ in blob.symbols}
    def view(name,dtype):
        address,n=offsets[name]
        return np.frombuffer(blob.payload,dtype,n//np.dtype(dtype).itemsize,address)
    front=view("optic_front",">u2").reshape(32,64)
    back=view("optic_back",">u2").reshape(32,64)
    tiles=view("optic_tiles","u1").reshape(-1,32)
    assert len(tiles)==714
    # Only the skyline above the horizon has a camera-limited view.
    # The floor underneath it can scroll in either direction.
    offscreen=set((front&2047).ravel())-set((front[:,:48]&2047).ravel())
    offscreen-=set((back&2047).ravel())|set((front[21:]&2047).ravel())
    assert len(offscreen)>=32
    tail=sorted(offscreen)[-32:]
    order=sorted(set(range(769,1483))-set(tail))+tail
    slots=np.zeros(2048,np.uint16)
    slots[order]=np.arange(769,1483)
    for m in (front,back):
        m[:]=(m&0xf800)|slots[m&2047]
    tiles[:]=tiles[np.asarray(order)-769]
