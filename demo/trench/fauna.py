"""Original silhouettes for a ray nursery in the abandoned aqueduct."""
import math
import numpy as np
from PIL import Image, ImageDraw


def temple():
    """Western half of a stone arch. A mirror sprite closes the vault."""
    art = Image.new("L", (32,96))
    draw = ImageDraw.Draw(art)
    line = draw.line
    rect = draw.rectangle
    poly = draw.polygon
    # Capital, broken finial and brightly caulked masonry.
    rect((4,8,11,45),4)
    rect((5,5,9,10),3)
    line((6,3,6,9),9)
    line((10,7,10,10),6)
    rect((13,13,16,29),3)
    line((13,11,13,20),7)
    for y,c in enumerate((7,9,5,4,3,4,7,5)):
        line((2,y+9,13,y+9),c)
    for y,c in enumerate((9,7,4,6,5)):
        line((14,15+y,31,y+10),c)
    # A stone voussoir is a segment of the annulus. Each edge catches
    # light and each mortar joint carries a thin shadow.
    for y in range(10,44):
        for x in range(3,32):
            u=31.5-x
            v=39-y
            d=(u*u+v*v)**.5
            if d>29.5 or d<18.5 or v<0:
                continue
            k=int(d-18.5)
            a=math.atan2(u,v)/math.pi*11
            c=[3,5,8,4,4,5,5,5,6,7,9][k]
            if k in (3,4,5,6,7):
                c+=int(a)%2
                if a%1<.15:
                    c=3
            draw.point((x,y),c)
    # A key stone and lantern, aligned so the mirror closes them.
    poly(((28,10),(28,17),(31,23),(31,9)),4)
    line((28,10,31,9),10)
    line((28,11,28,16),7)
    line((30,15,31,17),8)
    rect((31,12,31,15),11)
    for y,c in enumerate((9,7,3,5,6)):
        line((1,y+37,15,y+37),c)
    line((2,42,14,42),3)
    # Fluting and lead ties. Fog closes over the footing at the bottom.
    for x,c in enumerate((7,5,4,5,3,4,3,4,3,4,7),3):
        line((x,43,x,94),c)
    for off in (57,78):
        line((2,off,14,off),6)
        line((2,off+1,14,off+1),3)
    line((12,43,12,54),8)
    line((11,45,11,48),10)
    line((12,62,12,74),6)
    line((4,63,4,72),7)
    # Kelp hanging from the archivolt.
    for x,y,n in ((2,12,11),(3,12,7),(14,16,9),(16,17,5),(21,15,5),
                  (2,38,7),(10,39,12),(15,39,7),(16,39,4),(24,21,5)):
        line((x,y+1,x,y+n),6)
        line((x,y,x,y+n//3),9)
    for x,y,n in ((1,9,3),(7,9,5),(10,38,4),(4,37,5),(21,14,2)):
        line((x,y,x+n,y),10)
    a=np.asarray(art).copy()
    y,x=np.mgrid[0:96,0:32]
    a[(a!=0)&(y>75+((x*13+y*7)%17))]=5
    return a


def spire():
    """Asymmetric broken counterpart to the twin columns."""
    art=Image.new("L",(16,64))
    d=ImageDraw.Draw(art)
    for x,h in enumerate((21,16,12,11,9,8,4,2,7,16,14,11,9,20,22,23)):
        n=6 if x%4==0 else 4 if x%2==0 else 3
        d.line((x,h,x,63),n)
        d.line((x,h,x,h+3),n+3)
    d.line((6,3,6,20),9)
    d.line((10,18,10,32),7)
    for y in (22,48):
        for i,c in enumerate((8,5,4,3)):
            d.line((0,y+i,15,y+i),c)
    d.line((14,25,14,41),6)
    d.line((5,26,5,37),6)
    d.line((6,31,6,36),9)
    return np.asarray(art)


def coral():
    art=Image.new("L",(32,48))
    d=ImageDraw.Draw(art)
    # The tips fork toward the sun. Reuse this fan on the two banks.
    limbs=[
        [(13,43),(16,34),(14,25),(11,19),(10,8),(13,5),(13,2)],
        [(14,33),(10,29),(6,20),(3,19),(1,15),(1,12)],
        [(13,25),(8,18),(8,15),(5,11),(5,7)],
        [(16,32),(20,21),(18,15),(18,8),(16,6),(16,4)],
        [(15,22),(11,8),(9,6),(9,1)],
        [(20,20),(21,13),(25,10),(25,6)],
        [(22,14),(20,9),(20,5)],
        [(15,35),(24,27),(25,21),(28,19),(29,15),(29,11)],
        [(24,25),(28,25),(30,22)],
        [(12,39),(7,31),(3,30),(1,26)],
        [(8,32),(8,27),(6,24)],
        [(16,36),(24,33),(26,29)],
    ]
    for width,ink in ((4,1),(3,11),(2,12),(1,13)):
        for p in limbs:
            d.line(p,ink,width=width)
            if width==1:
                d.line(p[-2:],14)
                d.point(p[-1],15)
    for p in limbs[:5]:
        d.line(p[:2],11,3)
    poly=[(0,39),(7,35),(11,37),(16,36),(27,36),(31,39),(31,47),(0,47)]
    d.polygon(poly,2)
    d.line(poly[:6],4)
    d.line((5,36,8,35,10,37),7)
    d.line((23,36,27,36,29,38),6)
    d.polygon(((0,43),(7,38),(11,42),(22,38),(31,42),(31,47),(0,47)),1)
    return np.asarray(art)


def manta(phase):
    """One oblique wing stroke. The tail describes the preceding beat."""
    art=Image.new("L",(32,24))
    d=ImageDraw.Draw(art)
    q=phase*math.pi/2
    high=round(4+3.5*math.sin(q))
    low=round(20-3*math.sin(q+.8))
    tip=round(20+3*math.cos(q))
    tail=[(i,round(10+2*math.cos((i-12)*.35-q))) for i in range(14,32)]
    d.line(tail,2)
    d.line(tail[1:6],5)
    # Far wing catches a narrow strip of sunlight.
    far=[(4,10),(9,7),(14,high+1),(tip-2,high),(16,high+3),(15,10),(18,12)]
    d.polygon(far,2)
    d.line(far[:4],5)
    d.line(far[2:4],8)
    d.polygon(((8,9),(14,high+3),(12,9)),3)
    # Disc and horns.
    d.polygon(((2,10),(4,8),(10,8),(16,10),(20,11),(15,14),(9,16),(5,14),(3,13)),1)
    d.line((4,10,1,9,0,8),2)
    d.line((5,13,2,14,0,13),2)
    d.line((2,10,5,8,9,8),7)
    d.line((9,9,14,9,17,11),4)
    # Near wing and trailing luminous dash.
    near=[(5,13),(9,15),(14,low-2),(tip,low),(17,low-3),(15,12),(12,11)]
    d.polygon(near,2)
    d.line(near[:4],4)
    d.line(near[2:4],6)
    d.line((11,14,16,low-2),3)
    d.line((6,12,9,12,14,14),4)
    d.line((3,12,4,12),9)
    d.point((7,10),8)
    d.point((10,11),6)
    return np.asarray(art)


def calf(phase):
    art=Image.new("L",(16,8))
    d=ImageDraw.Draw(art)
    n=(1,3,2,0)[phase]
    d.line((7,3,11,3,15,n),3)
    d.polygon(((0,3),(4,2),(8,n),(7,3),(9,4),(6,5),(10,7-n//2),(4,6),(2,4)),2)
    d.line((1,3,4,2,8,n),5)
    d.point((2,4),7)
    return np.asarray(art)


def lights(phase):
    art=Image.new("L",(8,8))
    d=ImageDraw.Draw(art)
    if phase>=2:
        d.line((3,6-phase,3,phase+1),6)
        d.line((6-phase,3,phase+1,3),6)
    d.point((3,3),5+phase)
    if phase==3:
        d.point((4,3),9)
    return np.asarray(art)
