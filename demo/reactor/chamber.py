"""Pressure vessel, animated field and conductive rails for Reactor."""
import math
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw


def vessel():
    # A half turn repeats the whole winding. Store the upper semicircle
    # only, then mirror it along both axes in the lower half of the map.
    y,x=np.mgrid[0:112,0:256]
    x=x-127.5
    y=y-111.5
    a=np.arctan2(y,x)
    r=np.hypot(x,y)
    phi=a/math.pi+1
    rng=np.random.default_rng(9521)
    image=np.ones_like(x)
    def paint(where,index):
        np.copyto(image,index,where=where)
    def ring(d,width,col):
        paint((r>=d)&(r<d+width),col)
    def arc(d,width,span,gate,col):
        paint((r>=d)&(r<d+width)&((phi*span)%1<gate),col)
    def winding(p):
        return 6+np.floor(p*8)%8

    # Coaxial cavity with static steel edges and two counter-rotating
    # families of windings. The thinner loops have different frequencies.
    paint(r>28,2)
    paint(r>100,1)
    pipe=abs((phi*14+.5)%1-.5)*r/14*math.pi
    paint((r>29)&(r<94)&(pipe<1),1)
    paint((r>32)&(r<88)&(pipe>=1)&(pipe<2),3)
    for k in range(3):
        angle=phi+(k-1)/3
        z=abs((angle*1.5+r*.005)%1-.5)*r
        paint((z<2)&(r<77)&(r>20),3)
        paint((z<.45)&(r<73)&(r>20),winding(-phi+r*.021))
    for z in [32,57,79,98]:
        ring(z-3,6,1)
        ring(z-3,1,3)
        ring(z+1,1,4)
        arc(z-1,2,12,.87,winding(phi*2+z/71))
        arc(z+4,2,36,.28,5)
        arc(z+7,1,6,.83,3)
    arc(42,1,5,.79,winding(-phi*2+.4))
    arc(50,1,13,.4,4)
    arc(64,2,28,.32,4)
    arc(68,1,10,.88,winding(phi*3))
    arc(74,1,64,.18,4)
    arc(90,1,6,.83,4)
    arc(93,1,42,.53,5)
    # Radial mounts and very fine joint detail on the outer hull.
    for k in range(10):
        theta=-math.pi*(k+.5)/10
        p=x*math.cos(theta)+y*math.sin(theta)
        q=np.abs(x*math.sin(theta)-y*math.cos(theta))
        gate=p>85
        paint(gate&(q<6),1)
        paint((p>88)&(q<5),3)
        paint((p>89)&(q<4),2)
        paint((p>90)&(q<2),1)
        paint((p>101)&(q<3),winding(k*.11+.008*p))
        paint((p>88)&(p<91)&(q<2),5)
        paint((p>95)&(p<98)&(q<4),4)
    ring(108,1,4)
    arc(111,1,21,.78,winding(-phi))
    ring(114,2,3)
    arc(118,2,52,.65,3)
    arc(121,1,4,.86,5)
    arc(126,2,13,.6,3)
    ring(128,1,4)
    arc(132,1,12,.78,winding(phi*3+.4))
    for i in range(180):
        xx=int(rng.integers(0,256))
        yy=int(rng.integers(0,112))
        image[yy,xx]=int(rng.integers(3,8))
    ring(24,1,4)
    arc(21,2,6,.8,winding(-phi*3+.5))
    ring(16,3,3)
    ring(13,1,5)
    paint(r<11,winding(phi+np.sin(.6*r)))
    ring(9,1,1)
    paint(r<5,5)
    return image.astype(np.uint8)


def frame(k,on):
    """One of four mirrored bulkhead panels, with a switched lamp grid."""
    im=Image.new("L",(32,32),1)
    d=ImageDraw.Draw(im)
    def rect(x,y,r,b,c):
        d.rectangle((x,y,r,b),fill=c)
    def path(seq,c):
        d.line(seq,fill=c)
    def poly(seq,c):
        d.polygon(seq,fill=c)
    lamp=(13,8,12,10) if on else (4,5,3,2)
    for x,c in enumerate([1,1,3,2,1,1,2,5,4,3,2,1,1,1,1,2,
                          1,2,2,2,3,1,1,2,4,5,3,1,3,2,1,1]):
        rect(x,0,x,31,c)
    for y in range(2,32,8):
        rect(0,y,5,y+5,2)
        rect(0,y,5,y,4)
        rect(0,y+3,4,y+3,1)
        rect(2,y+2,2,y+2,5)
    if k==0 or k==3:
        rect(4,4,27,27,1)
        poly([(6,6),(8,4),(25,4),(30,9),(30,22),(25,27),(8,27),(6,25)],3)
        poly([(7,8),(10,5),(24,5),(29,10),(29,21),(24,26),(8,26)],1)
        path([(5,13),(5,7),(9,3),(25,3),(30,8)],5)
        path([(6,19),(6,25),(8,27),(25,27),(30,22)],4)
        if k==0:
            for y in (8,13,18):
                poly([(9,y+3),(21,y+3),(25,y),(13,y)],lamp[2])
                path([(11,y+2),(21,y+2),(24,y)],lamp[0])
                path([(13,y+1),(20,y+1)],lamp[1])
        else:
            for radius,c in [(10,4),(9,2),(8,5),(7,1),(6,lamp[3]),
                             (5,lamp[2]),(4,lamp[0]),(2,lamp[1])]:
                d.ellipse((17-radius,15-radius,17+radius,15+radius),fill=c)
            path([(8,11),(9,10),(10,9)],7)
            path([(26,17),(25,19)],5)
        for x,y in [(9,2),(24,2),(9,28),(24,28)]:
            rect(x-1,y-1,x+1,y+1,2)
            d.point((x,y),fill=5)
    else:
        rect(11,0,23,31,1)
        rect(12,1,22,30,3)
        rect(13,2,21,29,1)
        for y in range(4,29,5):
            rect(14,y,20,y+2,lamp[3])
            rect(14,y,19,y+1,lamp[2])
            rect(15,y,18,y+1,lamp[0])
            rect(15,y,17,y,lamp[1])
        for y in range(5,32,11):
            path([(22,y-1),(26,y+3),(28,y+3)],1)
            path([(22,y),(26,y+4),(28,y+4)],3)
            path([(23,y+2),(26,y+5),(28,y+5)],5)
        if k==2:
            for x in (4,23):
                rect(x,13,x+5,20,1)
                rect(x,14,x+4,19,3)
                rect(x,14,x+4,14,5)
                rect(x+1,16,x+3,17,1)
                rect(x+1,16,x+2,16,6)
    return np.array(im)


def sprites(art):
    h,w=art.shape
    return art.reshape(h//8,8,w//8,8).transpose(2,0,1,3).reshape(-1,8,8)


def glints(out,write,patterns):
    """The bright mask uses the VDP's highlight ink in sprite line 3."""
    sheet=[]
    for core in (False,True):
        body=[]
        rays=[]
        for i in range(4):
            y,x=np.mgrid[0:32,0:64]
            dotted=(x+y)%2==0
            x=x-31
            y=y-15
            r=np.hypot(x,y)
            w=i+1
            art=np.zeros_like(x)
            art[(r<w*3)&dotted]=14
            art[r<2*w]=14
            art[(abs(x)<=1)&(abs(y)<3*w)]=14
            art[(abs(y)<=1)&(abs(x)<7*w)]=14
            art[(abs(x)==abs(y))&(r<w*2.7)]=14
            if core:
                # The engine glows behind the sculpture.
                art[r<5+2*w]=3
                art[r<4+2*w]=4
                art[r<3+2*w]=5
                art[r<2+2*w]=6
                art[r<1+2*w]=7
                art[abs(r-10-w)<.62]=12
                art[abs(r-10.9-w)<.44]=13
            else:
                # An anti-glare ring keeps the charge visible on white.
                art[r<2.8+.6*w]=15
                art[r<2.3+.5*w]=11
                art[r<2.1+.4*w]=13
            art[(x==0)&(abs(y)<2*w)]=13
            art[(y==0)&(abs(x)<5*w)]=13
            art[(y==0)&(abs(x)<3*w)]=8
            art[r<1+w*.55]=8
            if i>=2:
                art[(x==0)&(abs(y)<=w)]=8
                art[(abs(x)==abs(y))&(r<w*2)]=8
            if i==3:
                art[(abs(x)<27)&(y==0)]=13
                art[(abs(x)<16)&(y==0)]=8
                art[r<3]=8
            if core:
                # Sprite colours 14 on lines 0 through 2 keep their
                # intensity even when the sprite itself is in shadow.
                art[art==14]=4
                art[art==8]=14
                art[r<1+i]=14
            body.append(sprites(art[0:32,16:48]))
            rays.append(sprites(art[12:20,48:64]))
        sheet+=body+rays
    for i in range(4):
        y,x=np.mgrid[-4:4,-4:4]
        r=np.hypot(x,y)
        art=np.zeros_like(x)
        art[r<i*.75+1]=15
        art[r<i*.65]=13
        art[(y==0)&(abs(x)<=i)]=14
        art[r<1+i*.25]=8
        sheet.append(sprites(art))
    data=patterns(np.concatenate(sheet))
    assert len(data)==148*32
    write(out/"rx_glints.bin",data)


def dac(pal):
    a=np.clip(np.rint(pal),0,7).astype(np.int32)
    return a@np.array([2,32,512])


def colors(row):
    return np.array([list(map(int,x)) for x in row.split()],dtype=float)


def light(out,write,words):
    dark="001 101 112 123 135 036 057 367 667 102 212 413 513 624 735 756"
    ice="001 101 112 123 135 047 077 377 777 102 312 512 713 744 765 776"
    oil="001 101 112 124 235 057 177 577 777 102 312 612 723 754 775 776"
    gold="001 101 112 224 335 546 755 775 777 103 124 035 057 077 377 677"
    iron="001 101 112 213 413 613 733 765 777 103 124 036 057 077 377 677"
    # Carry violet through both rims of the iris to soften depth changes.
    ruby="001 101 112 213 324 535 746 766 777 103 124 236 447 557 677 777"
    rose="001 101 112 114 225 426 556 766 777 102 212 412 714 735 766 777"
    petal="001 101 112 113 225 426 556 766 777 103 213 414 626 747 766 777"
    shadow="001 101 112 113 124 225 435 655 766 102 212 313 514 725 747 767"
    foreground=[]
    background=[]
    for form,plate in enumerate(((dark,ice,oil),(dark,ice,iron),
                                (petal,ruby,gold),(shadow,rose,iron))):
        base=np.stack([colors(p) for p in plate])
        for accent in range(8):
            pal=base.copy()
            pal[:,[4,5,6,7,10,11,12,13]]+=accent*.15*np.array([1.,.75,.6])
            pal[:,[2,3]]+=(max(0,accent-4)*.35)
            pal[:,[8,15]]=7
            pal[0,14]=7
            foreground.extend(dac(pal).ravel())
        steel=("001 001 012 123 235 347","001 001 102 213 325 547",
               "001 001 102 213 424 645","001 001 112 123 224 435")[form]
        ray=np.array(((1,6,7),(6,2,7),(7,3,2),(5,3,7))[form])
        for phase in range(16):
            a=(np.arange(8)/8+phase/16)*math.tau
            intensity=((np.cos(a)+1)*.5)**3
            for power in range(4):
                rim=colors(steel)
                ink=rim[2]+intensity[:,None]*(ray-rim[2])*(.75+.16*power)
                ink+=np.maximum(0,(intensity[:,None]-.68))*power*1.6
                sparks=np.stack([ray*.78,ray*.25+5.25])
                background.extend(dac(np.concatenate([rim,ink,sparks])))
    write(out/"rx_body.bin",words(foreground))
    write(out/"rx_halo.bin",words(background))
    # The playable voice has a separate metal finish. Keep the two
    # mirrored bands of the chrome distinct through every bend.
    live=[
        "001 102 212 313 514 715 736 767 777 013 035 057 077 277 477 777",
        "001 101 212 412 613 733 754 775 777 113 125 146 267 477 677 777",
        "001 102 212 423 633 753 774 776 777 014 025 037 057 377 577 777",
        "001 102 113 225 345 457 677 776 777 112 413 513 734 755 766 777",
        "001 102 113 135 036 067 277 577 777 112 413 623 743 765 776 777",
    ]
    base=np.stack([colors(p) for p in (dark,ice,oil)])
    shades=np.array([-.65,0,.4])[:,None,None]
    stream=[]
    for key in range(9):
        i=key//2
        bright=colors(live[i])
        if key&1:
            bright=(bright+colors(live[i+1]))*.5
        for gain in range(1,5):
            pal=base+(bright+shades-base)*gain/4
            pal[:,[8,15]]=7
            pal[0,14]=7
            stream.extend(dac(pal).ravel())
    write(out/"rx_solo.bin",words(stream))
    # The last rising solo heats the twin rails to the colours of
    # the lift shaft. Only the DAC ramps change during this passage.
    hot=colors("001 001 102 213 424 645 112 212 313 413 523 623 733 754 754 776 "
               "001 102 202 313 513 623 733 744 765 303 413 513 613 723 744 765 "
               "001 102 203 313 523 733 734 754 777 304 403 513 523 723 754 766 "
               "001 102 203 324 623 733 734 754 777 303 413 523 623 733 754 777")
    release=[]
    wall=np.asarray(background).reshape(4,16,4,16)[3]
    pipe=np.asarray(foreground).reshape(4,8,48)[3,0]
    for level in range(16):
        wind=(level+13)%16
        idle=np.concatenate([wall[wind,0],pipe])
        cold=np.stack([(idle>>k)&7 for k in (1,5,9)],axis=1)
        amount=(level/15)**1.1
        ramp=cold*(1.-amount)+hot*amount
        ramp[16:]+=np.array([2.,1.4,.75])*math.sin(amount*math.pi)**2
        release.extend(dac(ramp))
    write(out/"rx_release.bin",words(release))


def discharge(out,write,words,backdrop,first):
    # A left-side electrode and its reflected partner can strike at
    # independent times. Keep the hardware background under the fork.
    full=np.concatenate([backdrop,backdrop[::-1,::-1]])
    strip=full[104:120,:112].copy()
    strip=np.where(strip>=4,2,1).astype(np.uint8)
    rng=np.random.default_rng(625)
    cells=[]
    refs=[]
    for k in range(3):
        im=Image.fromarray(strip)
        p=ImageDraw.Draw(im)
        x=np.arange(0,113,4)
        yy=7+2.3*np.sin(.15*x+k)+rng.normal(0,1.55,len(x))
        yy+=.75*np.cos(.36*x)
        yy[0]=yy[-1]=7
        path=list(zip(x.astype(int).tolist(),np.clip(np.rint(yy),2,13).astype(int).tolist()))
        p.line(path,fill=3 if k<2 else 2,width=5)
        p.line(path,fill=14 if k<2 else 3,width=3)
        for i in [3,9,16,23]:
            a,b=path[i]
            p.line([(a,b),(a+4,b-4),(a+8,b-3),(a+14,0)],fill=14 if k<2 else 4)
            a,b=path[i+3]
            p.line([(a,b),(a+7,b+2),(a+11,15)],fill=14 if k<2 else 3)
        p.line(path,fill=[15,15,4][k])
        cells.append(np.array(im).reshape(2,8,14,8).transpose(0,2,1,3).reshape(-1,8,8))
        ids=np.arange(28).reshape(2,14)+first+28*k
        refs.extend([ids|0x8000,ids[::-1,::-1]|0x9800])
    write(out/"rx_wire.bin",words(np.stack(refs)))
    return np.concatenate(cells)


def aperture(out,write,words,first):
    """Share the lift's actual central filaments with the incoming shot."""
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"geometry"))
    from ascent import elevator
    shaft,_=elevator()
    centre=shaft.reshape(32,64,8,8)[:28,12:20]
    ramp=np.array([0,1,2,6,7,8,9,10,11,12,13,14,15,15,15,15])
    cells,refs=np.unique(ramp[centre].reshape(-1,8,8),axis=0,return_inverse=True)
    left=(refs.reshape(28,8)+first)|0x8000
    write(out/"rx_aperture.bin",words(np.concatenate([left,left[:,::-1]|0x800],axis=1)))
    return cells.astype(np.uint8)


def emit(out,write,words,patterns,atlas):
    light(out,write,words)
    glints(out,write,patterns)
    # Counter-propagating water pulses. A quiet trailing edge is long
    # enough to erase the old wave even after two music ticks on PAL.
    u=np.arange(-14,30)
    crest=np.where(abs(u)<14,np.sin(math.pi*u/14)*np.cos(math.pi*u/28),0)
    strips=[]
    for magnitude in (1.45,2.7):
        for wave in (crest,-crest[::-1]):
            shift=np.rint(magnitude*wave).astype(int)
            strips.append(np.stack([32+shift,-224+shift],axis=1))
    write(out/"rx_ripple.bin",words(np.stack(strips)))
    backdrop=vessel()
    tiles=backdrop.reshape(14,8,32,8).transpose(0,2,1,3).reshape(-1,8,8)
    ids=np.arange(len(tiles)).reshape(14,32)+atlas+1
    bgmap=np.concatenate([ids,ids[::-1,::-1]|0x1800])
    write(out/"rx_field.bin",words(bgmap))
    banks=[tiles]
    for active in (False,True):
        for i in range(4):
            banks.append(sprites(frame(i,active)))
    banks.append(discharge(out,write,words,backdrop,atlas+577))
    banks.append(aperture(out,write,words,atlas+sum(map(len,banks))+1))
    return patterns(np.concatenate(banks))
