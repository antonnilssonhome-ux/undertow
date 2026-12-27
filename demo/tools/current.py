"""Glass for Current. One mirrored face, three independent inks."""
from art import *
import caustics
import math


def gamut():
    """A closed path through the DAC cube. Assign a unique colour to
    every point along a luminance- and hue-modulated target trajectory."""
    from scipy.optimize import linear_sum_assignment
    t=np.arange(512)*(np.pi/256)
    wheel=np.arange(3)[None,:]*np.pi*2/3+t[:,None]*3
    target=3.5+3.0*np.cos(wheel)+1.9*np.sin(5*t+1.4)[:,None]+.98*np.cos(2*wheel+7*t[:,None])
    d=(((target[:,None]-DAC[None])*WEIGHT)**2).sum(2)
    _,path=linear_sum_assignment(d)
    dist=np.sqrt(DIST)
    rng=np.random.default_rng(128)
    for it in range(7):
        for i in rng.permutation(512):
            for n in range(2,15):
                sel=(np.arange(n)+i)&511
                a,b=path[i-1],path[(i+n)&511]
                l,r=path[i],path[sel[-1]]
                gain=dist[a,l]+dist[r,b]-dist[a,r]-dist[l,b]
                if gain>1.3*(d[sel,path[sel[::-1]]]-d[sel,path[sel]]).sum()+.01:
                    path[sel]=path[sel[::-1]]
    assert len(set(path))==512
    y=np.arange(1664)[:,None]
    idx=(y+np.array([0,171,342]))&511
    ink=DAC[path[idx]]
    # Ingress through the pupil, then the whole spectrum. The last
    # ranks converge to arctic white as the score winds up.
    k=np.clip((y-130)/128,0,1)[:,:,None]
    ice=np.stack([ink[:,:,0]//3,(ink[:,:,0]+ink[:,:,1])*.45,3+ink.sum(2)*.22],axis=2)
    rgb=ice*(1-k)+ink*k
    heat=np.clip((y-1320)/160,0,1)[:,:,None]
    rgb+=heat*([5,7,7]-rgb)
    return words(np.rint(rgb).astype(int).clip(0,7)@[2,32,512])


def projection():
    # Projected edge lengths for a rotating square. Fractions below a
    # pixel are rounded once where angle and radius meet.
    radii=np.arange(64)[:,None]*4
    angle=np.arange(256)*(np.pi/512)
    faces=np.rint(np.stack([radii*np.cos(angle),radii*np.sin(angle)],axis=2))
    return words(faces.astype(int))


def glass():
    # Lay out the face from the ridge outwards. The use of a mirrored
    # bevel means the same patterns cover either side of the solid.
    y,x=np.mgrid[:512,:512]
    w=y&255
    s=(255.5-x)/np.maximum(1,w)
    u=256*np.minimum(s,1-s)
    bank=(y>=256)
    z=np.where(u<48,13,np.where(u<94,14,15))
    # Three deeply inset flutes with a black keyline, polished bevel
    # and a bright sliver of reflected light on one edge.
    pane=np.minimum(abs(u-48),abs(u-94))
    edge=np.minimum(u,pane)
    for r,col in ((5,2),(4,1),(3,6),(2,9),(1,3)):
        z[(edge<r)&(w>88)]=col
    z[(u>16)&(u<18)&(w>128)]=9
    z[(u>20)&(u<22)&(w>128)]=2
    z[(u>77)&(u<78.5)&(w>128)]=11
    z[(u>118)&(u<119.5)&(w>128)]=7
    z[(u>17)&(u<20)&(w>128)]=3
    metal=np.select([u<2,u<4,u<7,u<9,u<11,u<13],
                    [1,6,9,10,5,2],default=z)
    z[bank]=metal[bank]
    rim=(np.floor(u/18)%2==0)&(u>27)&(u<110)
    z[bank&rim]=np.where(pane<8,5,np.where(u%18<3,8,2))[bank&rim]
    z[(w<24)&(edge<5)]=3
    z[(s<0)|(s>1)|(w==0)]=0
    f=tiles(z)
    # Priority lights a whole 8 x 8 cell, including its clear pixels, and
    # a highlight there turns the backdrop grey. Light only solid cells.
    flags=np.where(f.all(1),0x8000,0)
    a,stream=dedup(f,flags,64,1,rows=64)
    a[32:]&=0x7fff
    b=a[:,::-1].copy()
    b[b!=0]^=0x800
    print("Tower",len(stream)//32,"tiles")
    return words(a)+words(b),stream,z


def shade(surface,color,size):
    # Screen-space highlights and shadows to illuminate the glass. The
    # overlay is made of eight tall 32 x 64 panels, split in the SAT.
    y,x=np.mgrid[:64,:256]
    a=y/64*math.tau
    u=x+3*np.sin(a+x*.032)+5*np.sin(a*.5+x*.02)**2
    f=np.sin(u*math.tau/12+math.tau*5/8+.72*np.cos(a*2))+.31*np.cos(a*2+x*.032)
    q=np.where(f<-.35,15,np.where(f>.5,14,0))
    rng=np.random.default_rng(9987)
    for x,y in rng.integers([0,2],[256,61],(16,2)):
        q[y,x]=int(rng.choice([1,1,3]))
        if x%4==0:
            q[y+1:y+3,x]=2
            q[y,x]=4
    q=caustics.fit(q,surface,color,size)
    return pack(tiles(q).reshape(2,4,8,4,64).transpose(0,2,3,1,4))


def rail():
    # A sliver of the third ink at the first visible palette access.
    y,x=np.mgrid[:256,:32]
    cols=[2,1,3,4,3,1,2,5,4,1,6,2,15,15,3,11,4,3,1,0,0,0,0,0,0,0,0,0,0,0,0,0]
    q=np.array(cols)[x]
    dy=np.minimum(y,223-y)
    # Segmented chromed runners, with a circular aperture at mid-height.
    k=(np.abs(y-4)+np.abs(x))
    q[(k<22)&(x<11)]=1
    for t in (12,54,93):
        edge=np.maximum(abs(x-9)-9,abs(dy-t)-6)
        face=abs(x-9)+2*abs(dy-t)
        q[(edge<=0)&(face<17)]=3
        q[(edge<0)&(face<15)]=6
        q[(edge<0)&(face<13)]=4
        q[(edge<0)&(face<12)]=2
        q[(edge<0)&(face<9)]=1
        q[(edge<0)&(face<5)]=14
    r=((x-8)**2+(y-111.5)**2)**.5
    for threshold,color in ((17,1),(15,5),(14,3),(12,4),(11,6),(10,1),(8,13),(7,1),(5,14),(3,7)):
        q[r<threshold]=color
    q[(x<4)&(dy%8<3)]=2
    q[(x>=4)&(x<6)&(dy%4==0)]=11
    q[(x==16)&(dy%8<5)&(dy<90)]=11
    q[(x==12)|(x==13)]=15
    return pack(tiles(q).reshape(8,4,4,64).transpose(0,2,1,3))


def ping():
    y,x=np.mgrid[:32,:32]+.5
    d=(x*x+y*y)**.5
    axis=np.maximum(0,(6-np.minimum(x,y))*5)
    diag=np.maximum(0,(2-abs(x-y))*8)
    out=b""
    for j in range(10):
        w=j/9
        size=6+14*w
        light=np.exp(-d*d/(size*.46)**2)*14
        light+=np.maximum(0,1-d/(size+2))**3*12
        light+=w*axis*.33*(np.maximum(0,1-d/32))**.45
        light+=w*diag*.4*(np.maximum(0,1-d/18))**.7
        out+=pack(tiles(np.rint(light).clip(0,15)).reshape(4,4,64).transpose(1,0,2))
    return words(colors("000 012 023 134 245 156 267 377 477 577 676 677 776 776 777 777"))+out


def ions():
    """A few reusable pinpricks of light for the break in the filament."""
    data=words(colors("000 102 202 303 414 514 624 735 745 756 756 766 776 776 777 777 "
                      "000 002 103 104 215 226 237 347 447 557 567 667 677 677 777 777"))
    for r in (1,1.7,2.4,3.8,4,4.7,5.7,7.8):
        n=8 if r<4 else 16
        y,x=np.mgrid[:n,:n]+.5-n/2
        d=np.hypot(x,y)
        glow=8*np.exp(-3*(d/r)**2)+10*np.clip(1-d/r,0,1)**.42
        shine=np.exp(-((x+.4*r)**2+(y+.4*r)**2)/(.24*r)**2)
        q=np.clip(np.rint(glow+8*shine),0,15)
        data+=pack(tiles(q).reshape(n//8,n//8,64).transpose(1,0,2))
    assert len(data)==32*22
    return data


def make():
    maps,stream,surface=glass()
    color,size=gamut(),projection()
    mask=shade(surface,color,size)
    edge=rail()
    assert len(mask)==8192 and len(edge)==4096 and len(stream)<864*32
    pal=colors("001 001 012 113 225 345 457 777 776 675 653 146 367 000 000 000")
    # Repeat the palette cycle from every origin. The extra 224 entries
    # at the end let a single assembler cursor span a whole frame.
    header=words([len(stream),0])+words(pal)
    data=header+maps+color+size+edge+mask+ping()+ions()+stream
    ensure(ASSET/"current.bin",data)
    print(f"Current {len(data):,} bytes")


if __name__=="__main__":
    make()
