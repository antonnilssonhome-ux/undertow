"""Encode three NOAA clips into the two-level VDP video stream.

The broad shapes live on the VDP. Every picture can also assemble up to
184 new 8x8 shapes from smaller 4x4 vectors in ROM. Only the small tiles
that gain the most from it get that extra precision. A 40x28 list of
references includes palette, mirroring and the dynamic bank flag. The
decoder expands horizontal runs into the VDP's 64-column name table.

Shapes, mirroring and palette are chosen together by the difference in
colour from the footage. The close-up has its own four ramps. The scene
loads them on the cut, so the other two shots keep theirs.

By default this rebuilds the stream with the shapes in the current asset
and gives the same file. --fit improves the shapes first, over all 384
pictures. Both need PyTorch. The cartridge build needs neither.

See CREDITS.md for sources. INPUTS below lists file digests and intervals.
"""
from pathlib import Path
import argparse
import collections
import hashlib
import struct
import time
import cv2
import numpy as np
import torch

HERE = Path(__file__).resolve().parents[1]
cv2.setNumThreads(1)
torch.manual_seed(5)
N = 184
SHOTS = (0,96,192,384)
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
# The second ramp also colours the bubbles, so it has no red in it.
CLOSEUP = [
    "013 302 403 503 413 224 324 613 614 434 534 725 635 746 656",
    "013 013 123 113 224 223 124 234 234 334 335 345 446 556 666",
    "201 202 013 113 214 116 124 514 235 234 335 436 357 746 667",
    "013 113 202 303 403 126 415 224 716 237 625 536 727 447 757"
]
def dac(ramps): return np.array([[[int(x) for x in c] for c in r.split()] for r in ramps])
LEVELS = np.array([0,42,80,113,145,176,208,255],np.float32)
# Everything below measures colour with red, green and blue scaled by EYE.
EYE = torch.tensor(np.sqrt(np.array([.92,1.19,.78],np.float32)))
CODES = torch.tensor(np.indices((8,8,8)).reshape(3,-1).T)
INKS = torch.tensor(LEVELS)[CODES]*EYE
GRID = torch.arange(64).reshape(8,8)
MIRROR = torch.stack([GRID,GRID.flip(1),GRID.flip(0),GRID.flip(0,1)]).reshape(4,64)
WORDS = 8*4*1023


Y,X = np.mgrid[:224,:320]/np.array([224,320]).reshape(2,1,1)-.5
SURFACE = np.stack([np.ones_like(X),X,Y,X*X,Y*Y,X*Y],-1).reshape(-1,6)


def still_water(picture):
    """Fit the smooth shading of the water and replace it with one ink.
    Whatever stands out from the water keeps its full contrast."""
    p = picture.reshape(-1,3).astype(np.float32)
    calm = (p[:,0]<30)&(p[:,2]<150)&(p[:,1]<75)
    for _ in range(4):
        fit = np.linalg.lstsq(SURFACE[calm],p[calm],rcond=None)[0]
        d = p-SURFACE@fit
        calm = (np.abs(d)*[1,1,.7]).max(1)<14
    soft = cv2.GaussianBlur(d.reshape(224,320,3),(3,3),.7).reshape(-1,3)
    a = (np.maximum(np.abs(soft),np.abs(d)*.7)*[1,1,.6]).max(1)
    a = np.clip((a-9)/14,0,1)
    a = a*a*(3-2*a)
    water = np.array([0,42,113],np.float32)
    return (water+d*a[:,None]).clip(0,255).reshape(224,320,3).round().astype(np.uint8)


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
            picture = np.clip(np.stack((r,g,b),2),0,255).astype(np.uint8)
            yield still_water(picture) if shot==1 else picture
        v.release()


def tiles(picture):
    """1120 rows of 64 weighted pixels."""
    t = picture.reshape(28,8,40,8,3).transpose(0,2,1,3,4).reshape(1120,192)
    return torch.tensor(t.astype(np.float32))*EYE.repeat(64)


def focus(picture, shot):
    """The bell in the close-up counts about double when tiles compete."""
    if shot!=1: return torch.ones(1120)
    a = picture.astype(np.float32)
    red = np.clip((a[...,0]-a[...,1]-45)/40,0,1)
    m = np.clip((cv2.GaussianBlur(red,(0,0),13)-.22)/.2,0,1)
    return torch.tensor(1+1.2*m.reshape(28,8,40,8).mean((1,3)).reshape(-1)).float()


def light(ramps):
    """Four ramps, then the same four in shadow."""
    a = torch.tensor(LEVELS)[torch.as_tensor(ramps).long()]*EYE
    return torch.cat([a,a*.5])


def shortlist(x, inks):
    """The three palettes with the smallest error if any shape were allowed."""
    e = torch.empty(len(x),8)
    q = inks.reshape(-1,3)
    for a in range(0,len(x),1024):
        b = x[a:a+1024]
        p = b.reshape(-1,3)
        m = (p@q.T*2-(q**2).sum(1)).reshape(-1,8,15).amax(2)
        e[a:a+1024] = (b*b).sum(1)[:,None]-m.reshape(-1,64,8).sum(1)
    keep = torch.zeros(len(x),8,dtype=torch.bool)
    return keep.scatter_(1,(-e).topk(3,1).indices,True)


def nearest(x, book, inks, keep):
    """Error and index of the best shape, for each row and palette."""
    score = torch.full((len(x),8),-1e12)
    index = torch.zeros(len(x),8,dtype=torch.long)
    for p in range(8):
        c = inks[p][book].reshape(len(book),-1)
        half, turned = (c*c).sum(1)*.5, c.T.contiguous()
        rows = torch.nonzero(keep[:,p])[:,0]
        for a in range(0,len(rows),1536):
            r = rows[a:a+1536]
            score[r,p],index[r,p] = (x[r]@turned-half).max(1)
    return ((x*x).sum(1)[:,None]-2*score).clamp_min(0), index


def quarters(x):
    return x.reshape(-1,2,4,2,4,3).permute(0,1,3,2,4,5).reshape(-1,48)


def refine(x, rows, detail, inks, keep):
    """Best four small shapes under one palette for the given rows."""
    e,i = nearest(quarters(x[rows]),detail,inks,keep[rows].repeat_interleave(4,0))
    e,p = e.reshape(-1,4,8).sum(1).min(1)
    error = torch.full((len(x),),1e12)
    bank = torch.zeros(len(x),dtype=torch.long)
    refs = torch.zeros(len(x),4,dtype=torch.long)
    error[rows],bank[rows] = e,p
    refs[rows] = i.reshape(-1,4,8).gather(2,p[:,None,None].expand(-1,4,1))[...,0]
    return error,bank,refs


def largest(gain, n):
    """Mark the n best tiles of every picture."""
    g = gain.reshape(-1,1120)
    return torch.zeros_like(g,dtype=torch.bool).scatter_(1,g.topk(n,1).indices,True).reshape(-1)


def distances(x, inks, p):
    return ((x.reshape(len(x),-1,1,3)-inks[p][:,None])**2).sum(-1)


def fit(x, weight, base, detail, closeup, rounds):
    """Alternate between choosing shapes and redrawing them. Each round sees
    a different sixth of the film and remembers the earlier ones."""
    fixed = light(dac(RAMPS))
    keep = [shortlist(x[a*1120:b*1120],fixed) for a,b in ((0,96),(192,384))]
    memory = None
    cool = CODES[:,0]<=CODES[:,1]
    for n in range(rounds):
        own = light(closeup)
        big,small,ink = torch.zeros(1023,960),torch.zeros(4096,240),torch.zeros(4,15,512)
        used,small_used = torch.zeros(1023),torch.zeros(4096)
        log = []
        for s,step in enumerate((6,5,8)):
            pictures = torch.arange(SHOTS[s]+n*5%step,SHOTS[s+1],step)
            rows = (pictures[:,None]*1120+torch.arange(1120)).reshape(-1)
            y,w,inks = x[rows],weight[rows]*(1.5 if s==1 else 1),own if s==1 else fixed
            ok = shortlist(y,inks) if s==1 else keep[s//2][rows-SHOTS[s]*1120]
            full = base[:,MIRROR].permute(1,0,2).reshape(-1,64)
            e,i = nearest(y,full,inks,ok)
            e,p = e.min(1)
            i = i.gather(1,p[:,None])[:,0]
            c = torch.nonzero(largest(e,420))[:,0]
            e2,p2,refs = refine(y,c,detail,inks,ok)
            u = largest((e-e2)*w,N)
            log.append(float(torch.sqrt(torch.where(u,e2,e).mean()/192)))
            k,f = i[~u]%1023,i[~u]//1023
            z = y[~u].reshape(-1,64,3).gather(1,MIRROR[f][:,:,None].expand(-1,-1,3))
            big.index_add_(0,k,distances(z,inks,p[~u]).reshape(-1,960)*w[~u][:,None])
            used += torch.bincount(k,minlength=1023)
            q,qp,qk = quarters(y[u]),p2[u].repeat_interleave(4),refs[u].reshape(-1)
            small.index_add_(0,qk,distances(q,inks,qp).reshape(-1,240)*w[u].repeat_interleave(4)[:,None])
            small_used += torch.bincount(qk,minlength=4096)
            if s==1:
                for v,b,shape in ((z.reshape(-1,3),p[~u],base[k]),(q.reshape(-1,3),qp,detail[qk])):
                    at = ((b%4)[:,None]*15+shape).reshape(-1)
                    dim = 1-.5*(b>=4).float()[:,None].expand_as(shape).reshape(-1)
                    total = torch.zeros(60,3).index_add_(0,at,v*dim[:,None])
                    count = torch.zeros(60).index_add_(0,at,dim*dim)
                    ink += (count[:,None]*(INKS**2).sum(1)-2*total@INKS.T).reshape(4,15,512)
        now = [big,used,small,small_used,ink]
        if memory:
            for a,b in zip(now,memory): a += b*.8
        memory = now
        print("round",n,"error per shot"," ".join("%.2f"%v for v in log),flush=True)
        base = torch.where((used>0)[:,None],big.reshape(1023,64,15).argmin(2),base)
        detail = torch.where((small_used>0)[:,None],small.reshape(4096,16,15).argmin(2),detail)
        if 2<n<10:
            ink[1][:,~cool] = 1e30
            closeup = CODES[ink.argmin(2)]
    return base,detail,closeup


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


def colors(ramps):
    out = bytearray()
    for ramp in ramps.tolist():
        out += struct.pack(">H",0x200)
        for r,g,b in ramp:
            out += struct.pack(">H",r*2+g*32+b*512)
    return bytes(out)


def candidates(x, inks, base_inks, detail, allowed):
    """The ten best large shapes, and the best detailed version, per tile."""
    keep = shortlist(x,inks)
    scores,names = [],[]
    for p,(turned,half) in enumerate(base_inks):
        rows = torch.nonzero(keep[:,p])[:,0]
        m = torch.full((1120,6),-1e12)
        i = torch.zeros(1120,6,dtype=torch.long)
        if len(rows):
            s = x[rows]@turned-half
            if allowed is not None: s[:,~allowed.repeat(4)] = -1e12
            m[rows],i[rows] = s.topk(6,1)
        scores.append(m)
        names.append(i+p*4092)
    m,at = torch.cat(scores,1).topk(10,1)
    names = torch.cat(names,1).gather(1,at)
    error = ((x*x).sum(1)[:,None]-2*m).clamp_min(0)
    return error,names,*refine(x,error[:,0].topk(460).indices,detail,inks,keep)


def encode(pictures, base, detail, closeup, dest, rate=300, steady=400):
    """rate is the error one byte must save. steady rewards a tile that
    keeps its shape from the picture before."""
    x = [tiles(p) for p in pictures]
    shot = [int(n>=96)+int(n>=192) for n in range(384)]
    weight = [focus(p,s) for p,s in zip(pictures,shot)]
    full = base[:,MIRROR].permute(1,0,2).reshape(-1,64)
    inks = [light(dac(RAMPS)),light(closeup),light(dac(RAMPS))]
    drawn = [i[:,full].reshape(WORDS,192) for i in inks]
    fast = [[(c.T.contiguous(),(c*c).sum(1)*.5) for c in d.reshape(8,4092,192)] for d in drawn]
    options,limits,seen = [],[],set()
    for n in range(384):
        s,allowed = shot[n],None
        if n<36:
            # Maelstrom preloads 379 shapes. The rest arrive 24 at a time.
            room = 379+24*(int(n/1.2)+1)-len(seen)
            e,i,*_ = candidates(x[n],inks[s],fast[s],detail,None)
            plain = torch.ones(1120,dtype=torch.bool)
            plain[e[:,0].topk(N).indices] = False
            new = collections.Counter()
            for name,gain in zip((i[plain,0]%1023).tolist(),(e[plain,-1]-e[plain,0]).tolist()):
                if name not in seen: new[name] += 1+gain/4e4
            allowed = torch.zeros(1023,dtype=torch.bool)
            allowed[list(seen)+[k for k,_ in new.most_common(max(0,room))]] = True
        found = candidates(x[n],inks[s],fast[s],detail,allowed)
        if n<36:
            plain = torch.ones(1120,dtype=torch.bool)
            plain[((found[0][:,0]-found[2])*weight[n]).topk(N).indices] = False
            seen |= set((found[1][plain,0]%1023).tolist())
        options.append(found)
        limits.append(allowed)
        if n%96==95: print("matched",n+1,"pictures",flush=True)
    hot = torch.zeros(WORDS)
    for _ in range(3):
        usage,total,chosen,last = torch.zeros(WORDS),[0,0,0],[],None
        for n in range(384):
            s,(e,names,e2,bank,refs) = shot[n],options[n]
            if n in SHOTS: last = None
            cost = e+rate*(2-hot[names])
            if last is not None:
                name,ok = last
                if limits[n] is not None: ok = ok&limits[n][name%1023]
                held = ((x[n]-drawn[s][name])**2).sum(1)+rate*(2-hot[name])-steady
                names = torch.cat([names,name[:,None]],1)
                cost = torch.cat([cost,torch.where(ok,held,torch.tensor(1e12))[:,None]],1)
            cost,k = cost.min(1)
            name = names.gather(1,k[:,None])[:,0]
            gain = (cost-e2-rate*7)*weight[n]
            best = gain.topk(166 if n in (366,367) else N).indices
            if n: best = best[gain[best]>0]
            u = torch.zeros(1120,dtype=torch.bool)
            u[best] = True
            # Let a run grow to the right where the change is nearly free.
            g,d,c,y = name.reshape(28,40).clone(),u.reshape(28,40),cost.reshape(28,40),x[n].reshape(28,40,192)
            for j in range(1,40):
                left = g[:,j-1]
                e = ((y[:,j]-drawn[s][left])**2).sum(1)
                t = ~d[:,j]&~d[:,j-1]&(e+rate*.35<c[:,j])
                g[t,j] = left[t]
            name = g.reshape(-1)
            e = ((x[n]-drawn[s][name])**2).sum(1)
            total[s] += float(torch.where(u,e2,e).sum())
            usage += torch.bincount(name[~u],minlength=WORDS)
            chosen.append((name,u,bank,refs))
            last = name,~u
        hot[:] = 0
        hot[usage.topk(128).indices] = 1
        print("error per shot"," ".join("%.2f"%np.sqrt(t/(c*1120*192)) for t,c in zip(total,(96,96,192))),flush=True)
    hist,pages = collections.Counter(),[]
    for name,u,bank,refs in chosen:
        m = (name%1023+1)|((name%4092//1023)<<11)|((name//4092^4)<<13)
        o = torch.nonzero(u)[:,0]
        # A flagged entry takes the next dynamic tile in screen order.
        m[o] = (torch.arange(len(o))+1024)|((bank[o]^4)<<13)
        hist.update(v for v in m.tolist() if not v&1024)
        pages.append((m.reshape(28,40).tolist(),pack_detail(refs[o].numpy()),len(o)))
    common = {v:i for i,(v,_) in enumerate(hist.most_common(128))}
    stream,offsets = bytearray(),[]
    for rows,small,n in pages:
        offsets.append(len(stream))
        commands,literals = bytearray(),[]
        for row in rows: runs(row,common,commands,literals)
        if len(commands)&1: commands.append(0)
        stream += struct.pack(">HH",n,len(commands))+small+commands
        stream += np.array(literals,dtype=">u2").tobytes()
    out = colors(dac(RAMPS))
    out += pack_tiles(base.numpy().astype(np.uint8)+1)+pack_tiles(detail.numpy().astype(np.uint8)+1)
    out += np.array(list(common),dtype=">u2").tobytes()
    out += np.array(offsets,dtype=">u4").tobytes()+stream
    dest.write_bytes(out)
    dest.with_name("closeup.pal").write_bytes(colors(torch.as_tensor(closeup)))
    print(len(out),"bytes",dest)


def books(path):
    data = np.frombuffer(path.read_bytes(),np.uint8)
    split = lambda a,n: torch.tensor((np.stack((a>>4,a&15),-1).reshape(-1,n)-1).astype(np.int64))
    return split(data[128:128+1023*32],64),split(data[128+1023*32:][:32768],16)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--src",type=Path,default=HERE.parent/"out/undertow")
    p.add_argument("--dest",type=Path,default=HERE/"assets/medusa.vq")
    p.add_argument("--books",type=Path,default=HERE/"assets/medusa.vq",help="film to take the first shapes from")
    p.add_argument("--fit",type=int,default=0,help="rounds of refinement, 20 is plenty")
    args=p.parse_args()
    base,detail=books(args.books)
    closeup=torch.tensor(dac(CLOSEUP))
    pictures=list(frames(args.src))
    if args.fit:
        weight=torch.cat([focus(q,int(n>=96)+int(n>=192)) for n,q in enumerate(pictures)])
        base,detail,closeup=fit(torch.cat([tiles(q) for q in pictures]),weight,base,detail,closeup,args.fit)
        for ramp in closeup.tolist(): print(" ".join("".join(map(str,c)) for c in ramp))
    encode(pictures,base,detail,closeup,args.dest)
