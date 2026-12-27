"""Encode three NOAA clips into the two-level VDP video stream.

The broad shapes live on the VDP. Every picture can also assemble up to
184 new 8x8 shapes from smaller 4x4 vectors in ROM. Only the small tiles
with the largest visible errors get that extra precision. A 40x28 list of
references includes palette, mirroring and the dynamic bank flag. The
decoder expands horizontal runs into the VDP's 64-column name table.

See CREDITS.md for sources. INPUTS below lists file digests and intervals.
"""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "3"
os.environ["OMP_NUM_THREADS"] = "2"
from pathlib import Path
import argparse
import hashlib
import collections
import struct
import time
import cv2
import numpy as np

HERE = Path(__file__).resolve().parents[1]
cv2.setNumThreads(1)
N = 184
INPUTS = [
    ("twitch.mp4", "a9dfdc70e04ce13768f612eca2a852dd487689f54e9f000e180732f19e231038", 34.0, 96),
    ("medusa.webm", "35fecdb5b5df9bb7398eda107abf284e75b7e1c94ddbc9b5f80676f2ad6ca173", 47.6, 96),
    ("marianas.webm","72053267ced4a58c9c28e865937d00c0a35bb667da010b9b115558fbcfd12595", 22.40, 192),
]
# A shared dark end helps a filament survive across a palette boundary.
RAMPS = [
    "001 002 012 013 023 134 235 345 356 456 566 567 667 677 777",
    "001 102 202 303 313 414 524 625 735 745 756 766 767 776 777",
    "001 101 201 301 411 511 621 731 741 751 762 773 775 776 777",
    "001 012 112 113 223 224 324 335 436 446 546 557 657 667 777"
]
PAL = np.array([[[int(x) for x in c] for c in r.split()] for r in RAMPS],np.uint8)
LEVELS = np.array([0,42,80,113,145,176,208,255],np.float32)
RNG = np.random.default_rng(744)


def frames(src):
    for shot,(name,digest,sec,n) in enumerate(INPUTS):
        path = src/name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, name
        v = cv2.VideoCapture(str(path))
        v.set(cv2.CAP_PROP_POS_MSEC,sec*1000)
        for i in range(n):
            ok,frame = v.read()
            assert ok
            h,w = frame.shape[:2]
            t = i/(n-1)
            if shot == 0:
                x,y,f = .545, .5, 1
            elif shot == 1:
                x,y,f = .49-.08*t, .5, 1
            else:
                x,y,f = .376, .378+.035*t, .72+.05*t
            dh = round(h*f/2)
            dw = round(h*f*320/448)
            y = int(np.clip(round(h*y),dh,h-dh))
            x = int(np.clip(round(w*x),dw,w-dw))
            crop = frame[y-dh:y+dh,x-dw:x+dw]
            rgb = cv2.resize(crop,(320,224),interpolation=cv2.INTER_AREA)[:,:,::-1].astype(np.float32)
            sharp = rgb - cv2.GaussianBlur(rgb,(5,5),.95)
            rgb += sharp*(.55 if shot==1 else .27)
            r,g,b = rgb.transpose(2,0,1)
            # Match the cyan and coral lighting in the surrounding real-time scenes.
            l = r*.30+g*.58+b*.12
            blue = np.clip((b-r)*.025,0,1)
            hot = np.clip((r-g)*.04,0,1)
            gain = [1.32,1.19,1.14][shot]
            r = (r-9)*gain + hot*18
            g = (g-11)*gain + blue*2
            b = (b-5)*(gain*.90)+10 + hot*9
            if shot==1:
                # Translate the cyan abyss towards a quieter midnight blue.
                a = np.clip((64-r)/52,0,1)
                g -= a*41
                b -= a*25
            else:
                a = np.clip((65-l)/37,0,1)
                g = g*(1-a)+np.maximum(0,(l-15)*.85)*a
                b = b*(1-a)+(28+l*.75)*a
            yield np.clip(np.stack((r,g,b),2),0,255).astype(np.uint8)
        v.release()


def quant_table():
    allcolors = np.indices((32,32,32)).reshape(3,-1).T.astype(np.float32)*8+3.5
    light = np.concatenate((LEVELS[PAL],LEVELS[PAL]*.5))
    dif = allcolors[None,:,None,:] - light[:,None,:,:]
    d = (dif**2 * np.array([.92,1.19,.78],np.float32)).sum(3)
    ix = d.argmin(2)
    return ix.astype(np.uint8)+1, d.min(2).astype(np.int32)


def project(src):
    lut, loss = quant_table()
    idx, pal = [], []
    for i,img in enumerate(frames(src)):
        tile = img.reshape(28,8,40,8,3).transpose(0,2,1,3,4).reshape(-1,64,3)
        r,g,b = (tile.astype(np.uint16)>>3).transpose(2,0,1)
        key = (r<<10) | (g<<5) | b
        err = loss[:,key].sum(2)
        p = err.argmin(0)
        idx.append(lut[p[:,None],key])
        pal.append(p)
    return np.array(idx), np.array(pal,np.uint16)


def match(x,c):
    x = np.ascontiguousarray(x,dtype=np.float32)
    c = np.ascontiguousarray(c,dtype=np.float32)
    y = (c*c).sum(1)*.5
    result = np.empty(len(x),np.int32)
    for start in range(0,len(x),1024):
        b = x[start:start+1024]
        m = b @ c.T
        m -= y
        result[start:start+len(b)] = m.argmax(1)
    return result


def train(blocks, k, mirror):
    size = int(round(np.sqrt(blocks.shape[-1])))
    parts = blocks.reshape(-1,size,size)
    # Reserve one exact entry for each solid shade.
    parts = parts[np.ptp(parts,axis=(1,2)) > 0]
    parts = parts[RNG.choice(len(parts), min(len(parts),52000),replace=False)]
    if mirror:
        lr = parts[:,:,:size//2].sum((1,2)) > parts[:,:,size//2:].sum((1,2))
        parts[lr] = parts[lr,:,::-1]
        ud = parts[:,:size//2,:].sum((1,2)) > parts[:,size//2:,:].sum((1,2))
        parts[ud] = parts[ud,::-1,:]
    x = parts.reshape(-1,size**2).astype(np.float32)
    weight = (x.std(1)+.4)**.65
    c = x[RNG.choice(len(x),k-15,p=weight/weight.sum(),replace=False)]
    for it in range(13):
        best = match(x,c)
        sums = np.zeros_like(c)
        np.add.at(sums,best,x)
        counts = np.bincount(best, minlength=len(c))
        good = counts>0
        c[good] = sums[good]/counts[good,None]
        if not good.all():
            dev = ((x-c[best])**2).sum(1)
            c[~good] = x[RNG.choice(len(x),np.count_nonzero(~good),replace=False,p=dev/dev.sum())]
    c = np.vstack((np.arange(1,16)[:,None].repeat(size**2,axis=1),c))
    return np.round(c).clip(1,15).astype(np.uint8)


def assign(blocks,book):
    shape = blocks.shape
    x = np.ascontiguousarray(blocks.reshape(-1,shape[-1]))
    idx = np.empty(len(x),np.int32)
    flat = np.ptp(x,axis=1)==0
    idx[flat] = x[flat,0]-1
    idx[~flat] = match(x[~flat],book)
    return idx.reshape(shape[:-1])


def pack_tiles(x):
    return ((x[...,::2]<<4) | x[...,1::2]).tobytes()


def runs(row, hot, commands, literals):
    """Keep control bytes separate from word-aligned, contiguous literals."""
    i=0
    while i<40:
        x = row[i]
        if x&1024:
            commands.append(128+(x>>13))
            i+=1
            continue
        j=i+1
        while j<40 and row[j]==x: j+=1
        if j-i>=4 or (j-i>1 and x not in hot):
            commands.append(144+(j-i-1))
            literals.append(x)
        elif x in hot:
            commands.extend([hot[x]]*(j-i))
        else:
            while j<40 and not(row[j]&1024) and row[j] not in hot:
                if j+1<40 and row[j]==row[j+1]: break
                j+=1
            commands.append(192+(j-i-1))
            literals.extend(row[i:j])
        i=j


def pack_detail(indices):
    # One word each for the two upper vectors and the top four bits of
    # the corresponding lower vector. Then one byte each to finish.
    q=indices.astype(np.uint16)
    a,b,c,d=q.T
    return np.column_stack(((a<<4)|(c>>8),(b<<4)|(d>>8),
                            (c<<8)|(d&255))).astype(">u2").tobytes()


def encode(src, dest, preview):
    t0 = time.time()
    def log(*a): print("%.1fs"%(time.time()-t0),*a,flush=True)
    pixels,palette = project(src)
    log("palette projection",pixels.shape)
    base = train(pixels,1023,True)
    log("large vectors")
    flips = base.reshape(-1,8,8)
    full = np.vstack([flips[:,::v,::h] for v in [1,-1] for h in [1,-1]]).reshape(-1,64)
    fixed = assign(pixels,full)
    err = ((pixels.astype(np.float32)-full[fixed])**2).sum(-1)
    log("large fit",float(np.sqrt(err.mean()/64)))
    worst = np.argsort(-err,axis=1)[:,:N]
    cand = pixels[np.arange(len(pixels))[:,None],worst]
    small = cand.reshape(-1,N,2,4,2,4).transpose(0,1,2,4,3,5).reshape(-1,N,4,16)
    detail = train(small,4096,False)
    refs = assign(small,detail)
    formed = detail[refs].reshape(-1,N,2,2,4,4).transpose(0,1,2,4,3,5).reshape(-1,N,64)
    errors = ((cand.astype(np.float32)-formed)**2).sum(-1)
    log("detail fit",float(np.sqrt(errors.mean()/64)))
    stream, offsets = bytearray(), []
    counts,tiles,packets = [],[],[]
    hist = collections.Counter()
    for i in range(len(pixels)):
        f = fixed[i]
        pp = (palette[i].astype(np.int32)^4)<<13
        m = (f%1023 + 1) | ((f//1023)<<11) | pp
        sel = worst[i]
        gain = err[i,sel]-errors[i]
        use = gain>30
        use = np.nonzero(use)[0]
        use = use[sel[use].argsort()]
        sel = sel[use]
        n = len(sel)
        # A flagged entry takes the next dynamic tile in screen order.
        m[sel] = (np.arange(n)+1024) | pp[sel]
        hist.update(m[(m&1024)==0].tolist())
        tiles.append(m.reshape(-1,40).tolist())
        packets.append(pack_detail(refs[i,use]))
        counts.append(n)
        if i%24==0:
            view = full[f].copy()
            view[sel] = formed[i,use]
            screen = PAL[palette[i,:,None]&3,view-1]
            rgb = np.rint(screen.astype(np.float32)*(255/7)*np.where(
                palette[i,:,None,None]<4,1,.5)).astype(np.uint8)
            cv2.imwrite(str(preview/f"film{i:03}.png"),
                rgb.reshape(28,40,8,8,3).transpose(0,2,1,3,4).reshape(224,320,3)[:,:,::-1])
    hot={x:i for i,(x,n) in enumerate(hist.most_common(128))}
    for rows,detail_bytes,n in zip(tiles,packets,counts):
        offsets.append(len(stream))
        commands, literals = bytearray(), []
        for row in rows:
            runs(row,hot,commands,literals)
        if len(commands)&1: commands.append(0)
        stream += struct.pack(">HH", n,len(commands))
        stream += detail_bytes + commands
        stream += np.array(literals,dtype=">u2").tobytes()
    log("dynamic tiles",min(counts), "to",max(counts),"mean",np.mean(counts))
    out = bytearray()
    for ramp in PAL:
        out += struct.pack(">H",0x200)
        for r,g,b in ramp.tolist():
            out += struct.pack(">H",r*2+g*32+b*512)
    out += pack_tiles(base)+pack_tiles(detail)
    out += np.array(list(hot.keys()),dtype=">u2").tobytes()
    out += np.array(offsets,dtype=">u4").tobytes()+stream
    dest.write_bytes(out)
    log(len(out),"bytes",dest)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--src",type=Path,default=HERE.parent/"out/undertow")
    p.add_argument("--dest",type=Path,default=HERE/"assets/medusa.vq")
    args=p.parse_args()
    encode(args.src,args.dest,args.src)
