"""Orbital gate cross sections, a bank of horizontal sea samples and skyline."""
from art import *

SEA=colors("000 001 002 014 025 036 057 277 477 777 104 324 525 635 745 765")
GATE=colors("000 001 102 213 325 436 667 777 766 744 713 502 024 046 167 577")


def shore():
    # Keep one sample of two alternating materials for each projected
    # width. Offset the vertical scroll by 256 to change just one line.
    rng=np.random.default_rng(550)
    water=np.ones((2,128,512),np.uint8)
    x=np.arange(256)
    for k in range(128):
        w=(k+1)*.92
        for j in range(2):
            row=water[j,k,:256][::-1]
            # Long, dark waves. The sparse cobalt and magenta reflections
            # catch the racing lights. Tile repetition beyond the track
            # keeps the two full-depth texture banks comfortably in VRAM.
            a=rng.choice([1,2,3,4],size=16,p=[.15,.58,.23,.04])
            repeated=np.repeat(a,2+k//16)[:32]
            if j and k%7 in (0,1):
                repeated[rng.integers(10):rng.integers(12,21)]=5
            row[:]=np.tile(repeated,8)
            if k<54 and k%4==0:
                row[x<84]=(10,11,12)[k%3]
            # Bevelled runway with two different emissive materials.
            row[x<w]=1
            floor=x<w*.8
            row[floor]=2 if j==0 else 10
            row[x<w*.55]=10 if j==0 else 2
            row[x<w*.19]=2
            if (k//5)%3==0:
                row[x<w*.14]=11
            row[x<w*.025]=12 if j==0 else 7
            outer=abs(x-w*1.26)
            row[outer<w*.112+1]=1
            row[outer<w*.09]=3 if j==0 else 11
            row[outer<w*.045]=5 if j==0 else 14
            row[outer<max(.5,w*.018)]=6 if j==0 else 15
            rim=x-w
            row[abs(rim)<=w*.16+1]=1
            row[abs(rim)<=w*.125]=3
            row[(rim<0)&(abs(rim)<=w*.11)]=5
            row[abs(rim)<=w*.06]=6
            row[abs(rim)<=w*.036]=8
            row[abs(rim)<=max(.5,w*.012)]=9
            if j:
                row[(x>w*.65)&(x<w*.8)]=11
                row[(x>w*.69)&(x<w*.73)]=13
                row[x<w*.04]=14
            # At the horizon the two rails are only a few pixels apart.
            # Give both animation phases the same dim tips so the lights
            # fade into the water without flickering at the vanishing point.
            if k<6:
                rail=round(w)
                row[:rail+2]=1
                row[:rail-1]=2
                row[0]=(10,10,11,11,11,12)[k]
                row[rail]=(3,4,5,6,7,8)[k]
        water[:,k,256:]=water[:,k,255::-1]
    return water


def shell():
    """The VDP looks up one horizontal slice of the ring by half-width.
    Distance squared from a circle at x,y is x*x - (R*R-y*y)."""
    out=np.zeros((256,512),np.uint8)
    for w in range(1,256):
        x=np.arange(w)
        d=w*w-x*x
        t=np.array([1,2,4,6,7,7,5,4,3,1,1,12,13,14,15,14,13,12,1,1,2,8,9,10,11,1])
        a=d/(520+.59*x*x)
        ix=(a*len(t)).astype(int)
        col=t[ix.clip(0,len(t)-1)]
        col[ix>=len(t)]=0
        # The structure of the rim is symmetric, so the opposite bank
        # can use the VDP's horizontal flip bit.
        col[(w-x)==1]=1
        col[(w-x)==2]=6
        out[w,256:256+w]=col
        out[w,256-w:256]=col[::-1]
    return out


def quad(img):
    return pack(tiles(img).reshape(len(img)//8,-1,64).swapaxes(0,1))


def buoys():
    # A distant gate is four copies of the same quadrant. The 68000
    # takes over the projection as soon as the viewer is within 40 px.
    output=bytearray()
    for r in range(11,41):
        s=16 if r<=16 else 24 if r<=24 else 40
        y,x=np.mgrid[:s,:s]+.5
        a=r-np.hypot(x,y)
        t=np.array([1,6,7,4,3,1,13,15,13,1,9,10,1])
        b=(a*len(t)/(r*.19)).astype(int)
        pat=np.where((a>=0)&(b<len(t)),t[b.clip(0,len(t)-1)],0)
        if s>32:
            for v,h in ((0,0),(32,0),(0,32),(32,32)):
                output+=quad(pat[v:v+32,h:h+32])
        else:
            output+=quad(pat)
    ensure(ASSET/"buoys.chr",output)


if __name__=="__main__":
    sky=np.pad(source("flight",376,122)[:100],((28,0),(68,68),(0,0)),mode="edge")
    p,idx,f=fit(sky,banks=2,dither=6,starts=4)
    p[2],p[3]=SEA,GATE
    sea=shore()
    atlas=np.vstack([idx,tiles(sea[0]),np.zeros_like(idx),tiles(sea[1])])
    maps,gfx=dedup(atlas,np.r_[f,np.full(len(idx)*3,0x4000)],64,1,rows=64)
    ensure(ASSET/"bay.tiles",words(p)+words(maps[:32])+words([1,len(gfx)])+gfx+words(maps[48:]))
    last=1+len(gfx)//32
    assert last==870  # The live sunset transition loads the gate here.
    gate=tiles(shell())
    end=plate("gate",p,gate,np.full(len(gate),0x6000),512,base=last)
    assert end<=1014
    buoys()
    # Refract the entire harbour toward the colours of the submerged city.
    rgb=(p[...,None]>>np.array([1,5,9]))&7
    l=rgb @ [.32,.49,.19]
    target=np.stack([l*.32,l*1.12,l+1.6],axis=-1).clip(0,7)
    mixes=np.array([np.rint(rgb+(target-rgb)*(i/16)) for i in range(17)])
    ensure(ASSET/"dive.pal",words(mixes @ [2,32,512]))
    # General purpose sqrt lookup, one byte, integer input up to 65535.
    ensure(ASSET/"radius.lut",np.sqrt(np.arange(65536)).astype(np.uint8).tobytes())
