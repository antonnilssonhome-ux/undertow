"""Sprite components and lighting for the flight through sunlight."""
import numpy as np
from PIL import Image, ImageDraw


def wing(bend):
    a=Image.new("L",(32,24))
    d=ImageDraw.Draw(a)
    # One curved spar, split into the same pale, dark and bronze facets
    # as the mechanical ray. Either wing can bank or beat independently.
    def p(x,y):
        return (x,round(y+bend*(x/31)**1.5))
    root=p(0,6)
    ridge=p(10,5)
    cuff=p(21,8)
    tip=p(31,12)
    rear=p(24,14)
    joint=p(14,18)
    hook=p(6,19)
    wrist=p(8,10)
    panel=p(16,12)
    d.polygon((root,ridge,cuff,tip,rear,joint,hook,p(0,13)),1)
    d.polygon((root,ridge,wrist),12)
    d.polygon((ridge,wrist,panel),4)
    d.polygon((wrist,panel,hook),3)
    d.polygon((root,p(0,14),wrist),5)
    d.polygon((ridge,cuff,tip,panel),3)
    d.polygon((panel,rear,tip),2)
    d.polygon((panel,p(22,11),tip),6)
    d.polygon((joint,panel,rear),4)
    d.polygon((joint,panel,hook),2)
    d.line((root,ridge,cuff,tip),1)
    d.line((p(0,7),p(9,6),p(18,8)),14)
    d.line((p(0,10),p(5,10),p(11,14)),9)
    d.line((p(7,11),p(9,12)),13)
    d.line((cuff,p(26,11)),10)
    d.line((rear,joint,hook,p(0,13)),1)
    d.line((p(16,16),p(20,15)),5)
    return np.asarray(a)


def hull():
    a=Image.new("L",(16,32))
    d=ImageDraw.Draw(a)
    d.polygon(((2,2),(5,5),(10,5),(13,2),(15,10),(12,18),(9,23),
               (8,29),(6,25),(5,21),(2,17),(0,10)),1)
    d.polygon(((1,10),(4,6),(7,7),(4,15),(2,14)),6)
    d.polygon(((1,10),(3,6),(4,7),(2,12)),14)
    d.polygon(((12,7),(14,10),(12,15),(10,10)),3)
    d.polygon(((5,9),(8,6),(11,10),(8,23)),2)
    d.polygon(((5,9),(7,7),(7,20),(4,14)),4)
    d.polygon(((7,6),(9,7),(9,12),(7,13)),15)
    d.line((6,11,7,8),10)
    d.line((5,14,7,18,10,14),9)
    d.line((4,16,6,19),13)
    d.line((12,9,13,9),9)
    d.line((3,4,4,6),11)
    d.line((11,5,12,4),11)
    d.line((7,21,8,24),5)
    d.point((7,18),15)
    return np.asarray(a)


def tail(flex):
    a=Image.new("L",(8,8))
    d=ImageDraw.Draw(a)
    d.line((3,0,3+flex,7),1,2)
    d.line((3,0,3+flex,5),4)
    d.point((3+flex,6),13)
    return np.asarray(a)


def glints():
    """Broken sunlight. Ink 14 of sprite palette three is the highlight
    operator, so these points carry the hue of the projected sea below."""
    rng=np.random.default_rng(7633)
    y,x=np.mgrid[:96,:32]
    light=np.exp(-((31-x)/19)**2)*(.54+.17*np.cos(y*1.35))
    grain=rng.random((96,8))
    facets=np.repeat(grain,4,axis=1)
    facets=.65*facets+.35*rng.random((96,32))
    a=np.where(facets<light,14,0)
    for _ in range(72):
        x0=rng.integers(8,32)
        y0=rng.integers(96)
        ink=rng.integers(10,15)
        a[y0,x0:x0+rng.integers(2,10)]=ink
    return a


def moon_path():
    """The same facets catch the rim of the moon and shade the water.
    Arrange them by word within the tile for a strided VDP transfer."""
    lit=glints()
    rng=np.random.default_rng(26)
    y,x=np.mgrid[:96,:32]
    r=np.hypot((x-31.5)/22,(y-40)/40)
    facets=np.repeat(rng.random((96,8)),4,axis=1)
    rim=(np.abs(r-1)<.22)&(facets<.25)
    black=np.where((lit>0)|(facets<.18),15,0)
    dark=np.where(rim,14,np.where(r<1,black,0))
    dark=np.where((r>1.3)&(lit>0)&(facets<.12),11,dark)
    def arrange(light):
        tile=light.reshape(12,8,4,8).transpose(0,2,1,3)
        q=tile.reshape(48,16,4).astype(int)@np.array([4096,256,16,1])
        return q.T
    return np.concatenate([arrange(dark),arrange(lit)])


def motes(n):
    a=Image.new("L",(8,8))
    d=ImageDraw.Draw(a)
    if n==3:
        d.line((0,3,7,3),13)
        d.line((3,0,3,7),13)
    if n>=2:
        d.line((2,3,4,3),14)
        d.line((3,2,3,4),14)
    d.point((3,3),(7,11,14,15)[n])
    return np.asarray(a)


def wake():
    # A cold rim keeps the pilot's sparks visible against the white
    # solar disc. The flare is off centre so the ray can bank right
    # up to the edge of the picture. The right wing mirrors it.
    return [np.asarray([[int(x,16) for x in line] for line in tile]) for tile in (
        ("00000000","00000000","00050000","005d5000",
         "00080000","00000000","00000000","00000000"),
        ("00000000","00040000","004b4000","04dfd400",
         "004b4000","00070000","00000000","00000000"),
        ("0000300000000000","0000400000000000",
         "0000900000000000","0000b00000000000",
         "0304d40000000000","0038f80000000000",
         "004bfb4000000000","48dfffdb84008000",
         "004bfb4000000000","0038f83000000000",
         "0004d40400000000","0000b00000000000",
         "0000900000000000","0000600000000000",
         "0000400000000000","0000000000000000"),
    )]


def sprites():
    a=[]
    def add(part):
        h,w=part.shape
        for x in range(0,w,8):
            for y in range(0,h,8):
                a.append(part[y:y+8,x:x+8])
    for n in range(-4,5):
        add(wing(n*2))
    add(hull())
    for n in range(-2,3):
        add(tail(n))
    for strip in np.split(glints(),12):
        add(strip)
    for n in range(4):
        add(motes(n))
    # Reflected panels break into ribbons of light. Pixels 14 and 15
    # change the brightness of the actual sea underneath the ray.
    def reflected(part):
        y,x=np.indices(part.shape)
        p=np.where(part>=10,14,15)
        p=np.where((y%3==0)&(part<10),3,p)
        visible=((y%2==0)|(((x*5+y)%7)<2))&(part!=0)
        return np.where(visible,p,0)
    for n in range(-2,3):
        add(reflected(wing(n*4)))
    add(reflected(hull()))
    for n in range(-2,3):
        add(reflected(tail(n)))
    assert len(a)==246
    add(np.full((8,8),15))
    for spark in wake():
        add(spark)
    assert len(a)==253
    return np.asarray(a,np.uint8)


def eclipse():
    # One quarter, mirrored in both axes. It is drawn behind a cut-out
    # in the actual sun, so it only ever blocks direct sunlight.
    y,x=np.mgrid[:32,:32]
    r=np.hypot(31.5-x,31.5-y)
    dark=np.where(r>31,2,1)
    a=np.where(r<=32,dark,0)
    return a.reshape(4,8,4,8).transpose(2,0,1,3).reshape(16,8,8).astype(np.uint8)


def corona():
    """Three reflected pieces give the visible arc around the sun."""
    y,x=np.mgrid[-64:0,-64:0]
    r=np.hypot(x+.5,y+.5)
    a=np.arctan2(-x-.5,-y-.5)
    rng=np.random.default_rng(411)
    beams=np.maximum(np.cos(a*18)+.6*np.cos(a*30)+.4*np.sin(a*79),0)
    cloud=np.exp(-np.maximum(0,r-34)/(3+4*beams))
    mask=cloud>rng.random(r.shape)
    halo=np.where(mask&(r>=35)&(r<61),14,0)
    def sprite(q):
        return q.reshape(4,8,4,8).transpose(2,0,1,3).reshape(16,8,8)
    return np.concatenate([sprite(halo[:32,:32]),sprite(halo[:32,32:]),
                           sprite(halo[32:,:32])]).astype(np.uint8)


def grades(dawn,cloud):
    sunrise=[
        "000 112 123 224 235 345 445 545 645 745 754 764 765 775 776 777",
        "000 445 545 645 645 745 745 754 754 764 764 765 775 776 776 777",
        " ".join(dawn)," ".join(cloud),
    ]
    aqua=[
        "000 002 013 124 135 145 146 156 266 366 476 575 675 775 776 777",
        "000 326 436 446 546 645 655 755 765 765 775 776 776 776 777 777",
        "000 112 124 135 146 256 357 467 566 655 765 765 775 776 776 777",
        "000 102 113 124 235 346 446 546 646 745 754 764 765 775 776 777",
    ]
    eclipse=[
        "000 001 102 113 124 235 335 436 536 635 735 745 755 765 776 777",
        "000 112 123 124 225 235 335 435 535 635 635 645 655 756 776 777",
        "000 001 002 003 013 114 125 235 345 445 535 635 745 754 777 777",
        "000 001 101 102 112 113 124 225 335 435 545 655 755 776 776 777",
    ]
    glory=[
        "000 112 123 234 335 435 545 645 744 754 764 765 775 775 776 777",
        "000 545 645 745 754 764 764 765 765 775 775 776 776 777 777 777",
        "000 113 124 235 346 456 556 645 745 754 764 765 775 775 776 777",
        "000 102 113 224 335 435 645 745 754 764 764 765 775 776 776 777",
    ]
    night=[
        "000 001 112 113 124 235 345 355 366 467 477 577 677 776 776 777",
        "000 001 102 113 124 234 235 345 445 546 556 656 666 677 776 777",
        "000 001 002 012 013 024 035 046 056 156 257 367 477 577 677 777",
        "000 001 001 002 012 013 023 024 025 035 046 056 157 367 577 777",
    ]
    def rgb(group):
        return np.asarray([list(x) for line in group for x in line.split()],int)
    stages=list(map(rgb,(sunrise,aqua,eclipse,glory,night)))
    output=[]
    for i in range(33):
        k=min(3,i//8)
        phase=i-k*8
        p=np.rint((stages[k]*(8-phase)+stages[k+1]*phase)/8).astype(int)
        for beat in range(4):
            col=p.copy()
            if beat>=1:
                col[[10,11,12,27],1]+=1
            if beat>=2:
                col[[3,8,13,17,26,38,43,59],2]+=1
            if beat==3:
                col[[11,13,21,27,42,45,57,58],1]+=1
            output.extend(np.clip(col,0,7)@np.array([2,32,512]))
    return output
