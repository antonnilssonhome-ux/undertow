"""An implicit surface from contributions to a shared scalar field."""
from art import *
from scipy.spatial import cKDTree

N=128
COUNT=1056


def kernel():
    # 8x8 phases, 12x10 cells. The horizontal endpoints share one word,
    # so the 68000 has no odd bus accesses for an overlapping window.
    v,u,y,x,p=np.indices((8,8,10,12,2))
    r=np.hypot((x+p-5)*8-u,(y-4)*8-v)
    e=np.rint(18*np.exp(-(r/24)**2)*np.minimum(1,np.maximum(0,(40-r)/8))).astype(np.uint8)
    assert e.max()*7*2<=252
    return (e*2).tobytes()


def pair_table():
    # Optimise the 128 endpoint pairs, reserving exact codes for the
    # critical silhouette. Codes are closed under horizontal reflection.
    a,b=np.mgrid[0:32,0:32]
    valid=(b>a)&(b-a<=np.minimum(4+a/3,10))
    pts=np.stack([a[valid],b[valid]],axis=1)
    w=(1/(1+(pts[:,1]-pts[:,0])*.25))**.45
    w*=np.where(pts[:,1]<10,1.9,1)
    seed=list(range(4))
    while len(seed)<48:
        dist=cKDTree(pts[seed]).query(pts)[0]
        seed.append(int((dist*w).argmax()))
    pairs=np.vstack([np.stack([np.arange(32)]*2,axis=1),pts[seed],pts[seed,::-1]])
    x,y=np.mgrid[:256,:256:2]
    raw=np.stack([x.ravel()//2,y.ravel()//2],axis=1)
    targets=np.where(raw<18,raw,np.minimum(31,18+np.round(5*np.log2(np.maximum(18,raw)/18))))
    def terms(q):
        return np.c_[q,q.sum(1)*.52]
    _,idx=cKDTree(terms(pairs)).query(terms(targets))
    # The displacement operand is signed. Address the middle word.
    idx=np.roll(idx,16384)
    return pairs,words(idx*256)+words(idx*2)


def ramps():
    return np.array([colors(s) for s in (
        "000 001 002 014 025 036 167 377 777 677 477 257 145 124 113 102",
        "000 113 223 324 424 525 725 735 745 754 764 775 777 677 477 146",
        "000 102 303 414 625 644 743 754 764 775 776 777 667 556 455 413",
        "000 001 002 013 014 114 124 235 345 457 467 477 477 577 677 777")])


def library(pairs,pal):
    top,bottom=np.indices((N,N)).reshape(2,-1)
    cells=np.c_[pairs[top],pairs[bottom]]
    variants=[[0,1,2,3],[1,0,3,2],[2,3,0,1],[3,2,1,0]]
    def expand(v):
        return np.vstack([v[:,i] for i in variants])
    c=np.unique(np.sort(np.stack([np.sum(cells[:,k]*[32768,1024,32,1],1)
                                     for k in variants]),0)[0])
    unique=(c[:,None]>>np.array([15,10,5,0]))&31
    a,b,c,d=unique.T
    bend=abs(a-b-c+d)
    dist=np.maximum.reduce([abs(a-c),abs(b-d),abs(a-b),abs(c-d)])
    w=1/(1+bend*.55)
    w*=np.where(dist>5,1/(1+(dist-5)*.23),1.)
    w*=np.where(unique.mean(1)<9,2,1)
    w*=np.where(unique.mean(1)>22,.7,1)
    w*=np.where((dist==0)|(bend==0),1.6,1.)
    def terms(q):
        return np.c_[q,q.sum(1)*.55]
    q=terms(unique)
    chosen=[0]
    cost=np.full(len(q),np.inf)
    for i in range(COUNT-1):
        err=((q-q[chosen[-1]])**2).sum(1)*w**2
        np.minimum(cost,err,out=cost)
        chosen.append(int(cost.argmax()))
    selected=unique[chosen]
    _,indices=cKDTree(terms(expand(selected))).query(terms(cells))
    y,x=(np.indices((8,8)).reshape(2,1,-1)+.5)/8
    a,b,c,d=selected.T[:,:,None]
    u=a+(b-a)*x
    v=c+(d-c)*x
    s=u+(v-u)*y
    # Reconstruct a curved surface from the four corners. This curvature
    # term vanishes at the vertices and agrees on both sides of each edge.
    s+=(x*(1-x)+y*(1-y))*np.clip((s-7)/9,-.08,.75)*np.clip((20-s)/5,0,1)
    target=colors("000 001 002 025 477 777 267 036 125 113 223 424 525 725 745 765 776 777 754 743 625 413 625 644 743 754 764 775 777 754 644 413")
    rgb=LEVEL[(np.array(target)[:,None]>>np.array([1,5,9]))&7]
    lit=np.stack([np.interp(s,np.arange(len(target)),k) for k in rgb.T],axis=-1)
    cand=LEVEL[(pal[:3,1:,None]>>np.array([1,5,9]))&7]
    diff=lit[:,None,:,None,:]-cand[None,:,None,:,:]
    d=((diff*WEIGHT)**2).sum(-1)
    bank=d.min(-1).sum(-1).argmin(-1)
    px=d[np.arange(len(d)),bank].argmin(-1)+1
    px[s<.85]=0
    pat=pack(px)
    tags=(1+indices%COUNT)|((indices//COUNT)<<11)|(bank[indices%COUNT]<<13)|0x8000
    tags[indices%COUNT==0]=0
    print(len(cells),"patches,",COUNT,"basis tiles")
    return words(tags)+pat


def water():
    # One tuft of filaments. Their colour indices form a pulse train
    # that travels to the tips. The animation never reloads the tiles.
    h=256
    img=np.zeros((h,512),dtype=np.uint8)
    rng=np.random.default_rng(855)
    for row in range(h//8):
        tile=rng.choice([0,1,2],(8,32),p=[.98,.017,.003])
        img[row*8:row*8+8]=np.tile(tile,(1,16)) if row%2==0 else 0
    for i in range(10):
        x0=0
        edge=154+int(23*np.cos(i*44))
        p=i*2.7
        for j in range(0,edge):
            y=78+j
            k=(i+.32)/10
            x=256+int(k*(9+j*.45+11*np.sin(j*.037+p))+
                      min(1,j/30)*(np.cos(i*4+j*.055)*8+np.sin(i+j*.114)*3))
            code=4+(j//4+i*3)%11
            if j:
                l,r=min(x,x0),max(x,x0)
                img[y,l-1:r+2]=2 if i%2 else 3
                img[y,l:r+1]=code
            x0=x
    img[:,:256]=img[:,:255:-1]
    # An oscillating wireframe funnel takes over as the animal disperses.
    # A second bank of converging luminous ribs in deep perspective.
    y,x=np.mgrid[0:128,0:256]
    depth=128-y
    v=1960/(depth+8)
    u=(x+.5)*4/(depth+16)
    p=1+(depth//48)
    mesh=(np.abs(np.sin(u*np.pi))<.085)|(v%4<.35)
    p=np.where(mesh,4+v.astype(int)%11,p)
    p=np.where((v%8<1.6)&(v%8>1.3),7,p)
    p=np.where(depth<25,1,p)
    p[:,200:]=0
    loft=np.hstack([p[:,::-1],p])
    loft=np.vstack([loft,loft[::-1]])
    atlas=tiles(np.vstack([img,loft]))
    maps,gfx=dedup(atlas,np.full(len(atlas),0xe000),64,1057,rows=64)
    end=1057+len(gfx)//32
    print("Background starts at 1057, ends at",end)
    assert end<=1440
    curve=np.arange(1024)
    shape=512-96+np.rint(15*np.sin(curve*np.pi/128)+6*np.sin(curve*np.pi/51)
                          +3*np.sin(curve*np.pi/22))
    lines=words(np.c_[np.zeros(1248),np.r_[shape,shape[:224]]])
    thread=colors("025 036 167 377 777 776 557 326 215 114 014")
    lattice=colors("002 003 014 124 225 326 236 126 025 014 003")
    return words([len(gfx)])+words(maps)+lines+words(thread*2+lattice*2)+gfx


def dye(pal):
    a=(pal[:3,:,None]>>np.array([1,5,9]))&7
    def tone(lines):
        return (np.array([colors(x) for x in lines])[:,:,None]>>np.array([1,5,9]))&7
    b=tone(["000 001 102 204 315 426 627 747 777 766 657 436 325 214 103 102",
            "000 102 114 224 335 436 547 557 467 477 577 677 777 777 667 436",
            "000 102 114 224 436 347 157 167 377 477 677 777 677 467 356 315"])
    c=tone(["000 101 201 312 512 713 733 765 777 775 754 733 513 313 103 102",
            "000 103 114 214 215 315 416 527 637 647 657 667 777 776 755 513",
            "000 103 114 225 426 327 437 547 657 667 677 777 677 547 336 215"])
    d=tone(["000 001 003 014 115 236 347 567 777 667 557 326 215 114 103 102",
            "000 102 013 014 025 035 046 057 067 177 377 577 777 677 557 215",
            "000 102 113 124 235 146 057 067 277 477 677 777 677 467 356 124"])
    z=np.vstack([np.rint(p+(q-p)*((np.arange(16)/16)[:,None,None,None]))
                 for p,q in ((a,b),(b,c),(c,d),(d,a))])
    return words(z@[2,32,512])


def glints():
    y,x=np.mgrid[-16:16,-16:16]+.5
    angle=np.arctan2(y,x)
    r=np.hypot(x,y)
    out=bytearray()
    for i in range(4):
        image=np.zeros_like(x,np.uint8)
        mask=(r>12)&(r<14)&(np.sin(angle*4+i*1.57)>.62)
        image[mask]=14
        image[(r>8)&(r<10)&(x+y<-8)]=14
        image[(x+4)**2+(y+5)**2<6+i*2]=14
        image[(x+7)**2+(y+3)**2<2]=14
        image[(r>9)&(r<10)&(x+y>11)]=15
        out+=pack(tiles(image).reshape(4,4,64).swapaxes(0,1))
    return bytes(out)


if __name__=="__main__":
    pairs,table=pair_table()
    pal=ramps()
    ensure(ASSET/"bloom.bin",words(pal)+kernel()+table+library(pairs,pal)+dye(pal)+glints()+water())
