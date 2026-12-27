"""Convert authored pixel scenes to Mega Drive tiles and local palettes.

These routines work in VDP coordinates. 4 bits per pixel, priority,
palette and two hardware reflections are independent for each cell.
"""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / "assets"
LEVEL = np.array([0,44,80,113,145,176,208,255],np.float32)
DAC = np.indices((8,8,8)).reshape(3,-1).T
WEIGHT = np.array([1.0,1.14,.91],np.float32)
DIST = np.sum(((LEVEL[DAC[:,None]]-LEVEL[DAC[None,:]])*WEIGHT)**2,axis=2)
WORD = DAC[:,0]*2+DAC[:,1]*32+DAC[:,2]*512


def source(name,w,h):
    """Sample the source at the centre of each target pixel, in native RGB."""
    with Image.open(ASSET/(name+".png")) as im:
        pixels=np.asarray(im.convert("RGB"))
    return pixels[((np.arange(h)+.5)*len(pixels)/h).astype(int)[:,None],
                  ((np.arange(w)+.5)*pixels.shape[1]/w).astype(int)[None,:]]


def tiles(p):
    h,w,*extra=p.shape
    return (p.reshape(h//8,8,w//8,8,*extra).swapaxes(1,2)
             .reshape(-1,64,*extra))


def untile(p,w):
    n,_,*extra=p.shape
    return (p.reshape(-1,w//8,8,8,*extra).swapaxes(1,2)
            .reshape(-1,w,*extra))


def quant(p, dither=0):
    rgb=p.astype(np.float32)
    if dither:
        # Very small ordered error applied at a DAC threshold.
        rank=np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]],np.float32)
        rgb += (np.tile(rank,(len(p)//4,p.shape[1]//4))[:,:,None]-7.5)*(dither/16)
    return (np.searchsorted((LEVEL[1:]+LEVEL[:-1])*.5,rgb) @ [64,8,1]).astype(np.int32)


def choose(hist,n, required=()):
    """Greedy facility placement followed by weighted medoid refinement."""
    ids=np.flatnonzero(hist)
    if not len(ids):
        return np.zeros(n,np.int32)
    cost=DIST[np.ix_(ids,ids)] * hist[ids,None]
    sel=list(required)
    if len(sel):
        err=DIST[np.ix_(ids,sel)].min(1) * hist[ids]
    else:
        err=np.full(len(ids),np.inf)
    while len(sel)<n:
        k=np.minimum(cost,err[:,None]).sum(0).argmin()
        sel.append(int(ids[k]))
        err=np.minimum(err,cost[:,k])
    for it in range(3):
        assigned=DIST[np.ix_(ids,sel)].argmin(1)
        for j in range(len(required),n):
            active=assigned==j
            if active.any():
                sel[j]=int(ids[cost[active].sum(0).argmin()])
    return np.array(sel,np.int32)


def fit(rgb, banks=3, dither=0, required=(), starts=4):
    p=tiles(quant(rgb,dither))
    hist=np.zeros((len(p),512),np.float32)
    np.add.at(hist,(np.arange(len(p))[:,None],p),1)
    rng=np.random.default_rng(614)
    best = None
    for attempt in range(starts):
        # Start from well separated tiles, then alternate tile assignment
        # and fitting the fifteen opaque colours within each palette.
        centers=[int(rng.integers(len(p)))]
        for _ in range(banks-1):
            e=np.min([hist @ DIST[:,p[k]].min(1) for k in centers],axis=0)
            centers.append(int(rng.choice(len(p),p=e/e.sum())))
        code=np.stack([choose(hist[k],15,required) for k in centers])
        for it in range(10):
            cost=hist @ DIST[:,code].min(2)
            ids=cost.argmin(1)
            err=cost.min(1).sum()
            if best is None or err<best[0]:
                best=(err,code,ids)
            new=np.stack([choose(hist[ids==k].sum(0),15,required) for k in range(banks)])
            if np.array_equal(new,code): break
            code=new
    _,code,ids=best
    # Match the original RGB, including the fractional colour energy lost
    # when building histograms, against the selected DAC levels.
    rgbt=tiles(rgb.astype(np.float32))
    if dither:
        rank=np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]],np.float32)
        rgbt += (np.tile(rank,(2,2)).reshape(1,64,1)-7.5)*(dither/16)
    cand=LEVEL[DAC[code[ids]]]
    match=np.sum(((rgbt[:,:,None,:]-cand[:,None,:,:])*WEIGHT)**2,axis=3)
    ix=match.argmin(2).astype(np.uint8)+1
    pal=np.zeros((4,16),np.uint16)
    pal[:banks,1:]=WORD[code]
    return pal,ix,ids.astype(np.uint16)<<13


def colors(digits):
    return [int(s[0])*2 + int(s[1])*32 + int(s[2])*512 for s in digits.split()]


def words(a):
    return np.asarray(a,dtype=">u2").tobytes()


def pack(a):
    a=np.asarray(a,dtype=np.uint8).reshape(-1)
    assert a.max()<=15
    return ((a[::2]<<4) | a[1::2]).tobytes()


def ensure(path,blob):
    if not path.exists() or path.read_bytes()!=blob:
        path.write_bytes(blob)


def dedup(atlas, flags, width, base, left=0, top=0, rows=32):
    maps=np.zeros((rows,64),np.uint16)
    lookup={bytes(32):0}
    out=bytearray()
    for i,pat in enumerate(atlas.reshape(-1,8,8)):
        key=pack(pat)
        if key not in lookup:
            no=base+len(out)//32
            out.extend(key)
            for tag,v,h in [(0,1,1),(2048,1,-1),(4096,-1,1),(6144,-1,-1)]:
                lookup.setdefault(pack(pat[::v,::h]),no | tag)
        maps[top+i//width,left+i%width]=lookup[key] | flags[i]
    return maps,bytes(out)


def plate(name,palette,indices,flags,w,base=1,left=0,top=0,extra=b""):
    """64x32 plane padded to one VDP table, deduplicated and reflected."""
    map_,gfx=dedup(indices,flags,w//8,base,left,top)
    print(f"{name}: tiles {base}..{base+len(gfx)//32-1}, "
          f"{len(np.unique(palette))} colours including zero")
    assert len(gfx)<65536
    ensure(ASSET/(name+".tiles"),words(palette)+words(map_)+words([base,len(gfx)])+gfx+extra)
    return base+len(gfx)//32
