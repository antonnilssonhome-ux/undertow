"""Build original bathymetry, materials and camera-independent optical tables."""
from pathlib import Path
import argparse
import colorsys
import math
import numpy as np
import fauna


DEPTH = (10,11,12,13,14,15,16.2,17.4,18.6,19.8,21,22.5,
         24,25.8,27.7,29.8,32,34.8,38,41.5,45.5,50,56,62.8)
SHARED = 12
EYE_BIAS = 15
EYE_ROWS = 24
MATERIALS = 8
FOV = 80
AZIMUTH = 384
FINE = AZIMUTH*4
FOCUS = 64
PHASES = 4
TOP = 20
ROWS = 72
FOG_ROWS = 52


def save(path,data):
    if isinstance(data,str):
        data=data.encode("ascii")
    if not path.exists() or path.read_bytes()!=data:
        path.write_bytes(data)


class Table:
    def __init__(self):
        self.payload = bytearray()
        self.symbols = []
        self.defs = []

    def define(self, name, value):
        self.defs.append(f"#define {name} {value}")

    def put(self, name, values, ctype="u16"):
        t={"u16":">u2","s16":">i2","u32":">u4","u8":"u1"}[ctype]
        data=np.asarray(values).astype(t)
        assert not len(self.payload)&1
        self.symbols.append((name,len(self.payload),data.size,ctype))
        self.payload+=data.tobytes()
        if data.nbytes&1:
            self.payload+=bytes([0])

    def save(self,out):
        save(out/"trench.bin",self.payload)
        inc=['    .section .rodata', '    .align 2', 'trench_data:',
             '    .incbin "trench.bin"']
        header=[*self.defs, "#ifndef __ASSEMBLER__"]
        for name,pos,size,ctype in self.symbols:
            inc.extend((f"    .globl {name}", f"    .set {name},trench_data+{pos}"))
            header.append(f"extern const {ctype} {name}[{size}];")
        header.append("#endif")
        save(out/"trench_table.inc","\n".join(inc)+"\n")
        save(out/"trench_table.h","\n".join(header)+"\n")


def ocean():
    """A crater, a ring of half-drowned towers and a terraced sanctuary."""
    rng=np.random.default_rng(7633)
    y,x = np.mgrid[-128:128,-128:128]
    r = np.hypot(x,y)
    # Several octaves of smooth periodic noise. The first slopes are long
    # enough to survive the wider world-space spacing of the far samples.
    relief = np.zeros_like(r)
    ripple = np.zeros_like(r)
    for wavelength,weight in ((52,1.3),(29,.82),(17,.48),(10,.26),(5,.12)):
        for _ in range(4):
            a,phase = rng.random(2)*math.tau
            u = np.cos(a)*x+np.sin(a)*y
            # The camera takes steps of one to seven cells. Shorter waves
            # would appear and vanish between two pictures.
            if wavelength>=17:
                relief += weight*np.sin(u*math.tau/wavelength+phase)*.6
            elif wavelength>=10:
                ripple += np.sin(u*math.tau/wavelength+phase)*.35
    wall = np.clip((r-59)/16,0,1)
    isles = np.exp(-((r-28)/10)**2)
    slope=np.clip(wall*4+isles*3+relief*2-1,0,5)
    slope = np.where((r>41)&(r<60),np.minimum(slope,3),slope)
    # A passage through the northern approach.
    path=(abs(x)<12)&(y<0)
    slope = np.where(path,0,slope)
    # Raised roads join the towers, the square and the stairs. The ring
    # runs just inside the camera path, so it curves away up ahead. All
    # are three cells wide, more than one step of a near ray.
    away = abs(r-41)-1.5
    for j in range(10):
        a = (j+(.3 if j%2 else .8))*math.tau/10
        u = np.cos(a)*x+np.sin(a)*y
        v = np.cos(a)*y-np.sin(a)*x
        if np.sin(a)<-.75:
            continue
        spoke = np.where((u>(24 if j%2 else 34))&(u<(70 if j%2 else 42)),abs(v)-1.5,99)
        away = np.minimum(away,spoke)
    avenue = np.where((y<-24)&(y>-84),abs(x)-3.5,99)
    away = np.minimum(away,avenue)
    road = away<=0
    # Sand drifts up to the kerb and never hides it.
    slope = np.minimum(slope,1+np.clip(away,0,9)*.5)
    h=np.rint(slope)
    h[road]=2
    # Sand keeps to three quiet tones. The bright ones belong to the ruins.
    dy,dx=np.gradient(slope)
    light = -dx*.65-dy*.48+ripple*.24
    color = 2+(light>.22)-(light<-.22).astype(int)
    color[road] = 4
    color[(away>0)&(away<=2.5)] = 1
    def pattern(mask, level, material):
        h[mask]=level
        if np.isscalar(material):
            color[mask]=material
        else:
            color[mask]=material[mask]

    def stone(xx,yy,half,ht,glow=6,fall=None):
        """A solid tower. Every part is at least two cells deep, so a ray
        cannot step over it and the faces hold still as the camera turns."""
        u=x-xx
        v=y-yy
        d=np.maximum(np.abs(u),np.abs(v))-half
        lit=u+v<0
        pattern(d<=2,2,np.where(lit,3,1))
        shaft=d<=0
        pattern(shaft,ht,np.where(lit,4,1))
        # A lamp shines through the middle of every side.
        if glow and fall is None:
            pattern(shaft&((u==0)|(v==0)),ht,glow)
        if fall is None:
            return
        # One side has come down. Only the lamp that runs into the break is
        # left. The other would show its whole length through the gap.
        dx,dy=((1,0),(0,1),(-1,0),(0,-1))[fall%4]
        pattern(shaft&(u*dx+v*dy>=1),ht-3,np.where(lit,4,1))
        if glow:
            color[shaft&(u*dy-v*dx==0)]=glow

    # Successive terraces cap the submerged caldera.
    d=np.maximum(abs(x),abs(y))
    for i,w in enumerate((23,20,17,14,11,8)):
        pattern(d<=w,1+i*2,np.where((d==w)&(i%2==0),4,2+(x+y<0)))
    pattern(d<=6,12,6)
    pattern(d<=4,14,3)
    pattern(d<=2,15,5)
    # Slender sun pillars on the offshore ring. A second pair marks the gate.
    for j in range(10):
        a = (j+.8)*math.tau/10
        xx,yy=round(34*math.cos(a)),round(34*math.sin(a))
        if abs(xx)<15 and yy<0:
            continue
        stone(xx,yy,2,8+j*2%3,6 if j%2 else 0,j)
    for j in range(9):
        a=(j+.75)*math.tau/9
        stone(round(69*math.cos(a)),round(69*math.sin(a)),2,9+j%2,0,j+1)
    for xx in (-9,9):
        stone(xx,-27,2,11,6)
        stone(xx,-18,2,12,6)
    # Lamp posts, two cells square, light the inner edge of the ring road.
    for j in range(20):
        a = (j+.5)*math.tau/20
        xx,yy = math.floor(38*math.cos(a)),math.floor(38*math.sin(a))
        if abs(xx)<12 and yy<0:
            continue
        post = (x>=xx)&(x<=xx+1)&(y>=yy)&(y<=yy+1)
        # The lamp fills two opposite corners. Every side shows one half
        # in light and one in stone.
        pattern(post&(h<=5),5,np.where((x-xx)==(y-yy),6,2))
    # The temple stairs emerge in the direction of the last turn.
    aisle=(abs(x)<5)&(y<0)&(y>=-26)
    h[aisle]=np.clip((y[aisle]+26)//2,0,12)
    lane=abs(x[aisle])
    color[aisle]=np.where(lane==4,7,3+((y[aisle]&1)&(lane!=3)))
    return h.astype(int),color.astype(int)


def ray_tables(b):
    b.define("DEPTHS",len(DEPTH))
    b.define("SHARED",SHARED)
    b.define("EYE_BIAS",EYE_BIAS)
    b.define("EYE_ROWS",EYE_ROWS)
    b.define("MATERIALS",MATERIALS)
    b.define("COURSES",",".join(str(round(2.5*FOCUS/d)) for d in DEPTH[:SHARED]))
    b.define("LATE_COURSES",",".join(str(round(2.5*FOCUS/d)) for d in DEPTH[SHARED:]))
    b.define("LAST_COURSE",sum(d<=32 for d in DEPTH))
    b.define("SECTORS",AZIMUTH)
    b.define("LATTICE",PHASES)
    # Subcell movement without carrying x and y through a 68000 multiply.
    # A physical address delta fits directly in the indexed addressing mode.
    angles=np.arange(-FOV//2,AZIMUTH+FOV//2)[:,None]+(np.arange(len(DEPTH))<SHARED)*.5
    angles*=math.tau/AZIMUTH
    dis=np.array(DEPTH)[None,:]
    rays=[]
    for q in range(4):
        # Preserve half-cell ties at exact compass angles across libm
        # implementations before rounding to the nearest even integer.
        x=np.rint(np.round(np.cos(angles)*dis+.5*(q&1),12))
        y=np.rint(np.round(np.sin(angles)*dis+.5*(q>>1),12))
        rays.append((x+y*256)*2)
    assert np.abs(rays).max()<=32767
    b.put("trench_rays",rays,"s16")
    sine=np.sin(np.arange(FINE)*math.tau/FINE)
    b.put("trench_sin",np.rint(sine*256),"s16")
    swell=np.sin(np.arange(512)*math.tau/256)
    b.put("trench_swell",np.rint(swell*16),"s16")
    # The render loop adds a roll-dependent offset before marching each ray.
    tilt=[]
    for bank in range(-8,9):
        dx=(np.arange(40)-19.5)/19.5
        v=np.rint(dx*bank)*2
        tilt.append(v)
    b.put("trench_lean",tilt,"s16")


SHALLOWS = [
    "000 001 012 013 024 035 045 056 066 176 477 777 402 724 754 776",
    "012 012 014 024 034 035 045 055 066 176 276 376 477 577 676 777",
    "013 012 013 023 124 235 146 166 276 377 575 776 733 744 765 776",
    "001 001 012 013 024 035 046 177 377 577 777 302 612 733 754 776",
]
SUNLIT = [
    "000 002 013 024 035 045 056 066 176 377 577 777 513 734 764 777",
    "012 013 024 035 045 046 056 066 176 276 377 477 577 677 776 777",
    "013 012 013 024 134 245 156 176 376 477 675 777 733 744 765 776",
    "001 001 012 024 035 046 056 177 377 577 777 302 612 733 754 776",
]
DEPTHS_VIOLET = [
    "000 001 102 113 124 135 235 146 157 267 477 777 502 725 755 777",
    "102 102 113 124 125 135 235 246 256 357 467 477 577 677 777 777",
    "102 102 103 113 214 225 335 446 556 657 755 776 733 744 765 776",
    "001 001 102 113 124 235 346 367 477 677 777 402 712 733 755 776",
]
SANCTUARY = [
    "000 002 013 024 034 045 046 056 066 176 376 676 512 744 576 776",
    "002 012 013 024 035 045 046 056 066 176 276 375 575 676 776 777",
    "002 002 013 023 124 135 146 166 276 476 575 776 733 744 765 776",
    "001 001 012 023 034 045 056 176 277 477 777 302 612 733 754 776",
]

ABYSS = [
    "000 001 012 023 033 043 053 064 174 374 575 776 403 624 754 776",
    "001 001 012 023 033 043 053 064 174 375 575 675 776 776 777 777",
    "001 001 012 023 034 135 145 256 376 475 675 776 722 744 765 776",
    "001 001 012 023 034 045 055 166 276 575 776 302 612 733 754 776",
]
CROWN = [
    "000 102 113 214 215 326 426 537 747 767 777 777 421 634 754 776",
    "102 103 104 215 315 326 426 437 547 657 767 777 777 777 777 777",
    "102 102 103 114 225 236 337 457 577 677 776 777 733 745 765 776",
    "001 001 102 113 124 235 346 367 477 677 777 402 712 733 755 776",
]
DAWN = [
    "000 102 203 213 424 524 634 744 753 764 775 777 124 246 467 677",
    "102 102 203 213 424 524 634 644 754 764 775 776 777 777 777 777",
    "102 102 113 214 225 336 536 646 756 766 776 777 146 267 477 677",
    "001 001 102 113 214 325 536 646 755 766 777 012 034 056 277 477",
]


def chroma(steps, a, b):
    a,b=[np.asarray([list(x) for line in group for x in line.split()],dtype=int)
         for group in (a,b)]
    for k in range(steps+1):
        yield np.rint(a+(b-a)*k/steps).astype(int)


def bend_lighting(tones,pressure,pitch):
    """Keep colour in a bend between complementary light sources."""
    weight=np.array((3-pressure,pressure-abs(pitch),abs(pitch)))/3
    rgb=np.einsum("ijk,i->jk",tones,weight)
    if weight.max()==1:
        return rgb.astype(int)
    for i,base in enumerate(rgb):
        source=tones[:,i]
        peak=source.max(axis=1)
        amount=(peak-source.min(axis=1))*weight
        chroma=amount.sum()
        if chroma<=1 or base.min()>=5:
            continue
        # Walk from jade through blue and violet to amber. Weight hues
        # by chroma, so white highlights do not bias the mix toward red.
        hue=np.array([colorsys.rgb_to_hsv(*c)[0] for c in source/7])
        hue=(hue-.235)%1+.235
        value=peak@weight
        arc=colorsys.hsv_to_rgb((hue@amount/chroma)%1,chroma/value,value/7)
        # Restore only the chroma lost to cancellation. Preserve luma
        # so the light and shadow of each stone course stay in order.
        loss=1-(base.max()-base.min())/chroma
        delta=7*np.asarray(arc)-base
        delta-=delta@np.array([.213,.715,.072])
        rgb[i]=base+delta*min(.86,max(0,1.6*loss))
    return np.rint(np.clip(rgb,0,7)).astype(int)


def lighting(b):
    pulses=[]
    ambient=[]
    colours=np.array([2,32,512])
    for p in (*chroma(8,SHALLOWS,SUNLIT),*chroma(8,DEPTHS_VIOLET,SANCTUARY)):
        assert np.array_equal(p[6],p[22])
        ambient.append(p[32:]@colours)
        for k in range(8):
            pal=p[:32].copy()
            pal[[8,9,14,15],:]+=k//5
            pal[13,1]+=k//3
            pal[[27,28,29],0]+=k//2
            pal[[25,26,30],0]+=k//4
            pal[[24,26,29],1]+=k//5
            pulses.append(np.clip(pal,0,7)@colours)
    b.put("trench_pal",pulses)
    b.put("trench_sea",ambient)
    # Three pressure rows hold 3, 5 and 7 pitch colours. The centre of
    # row p lies at p*(p+1)-1. Store pitch biased by 3 as an unsigned byte.
    colors=[]
    rgb=lambda x:np.asarray([list(s) for row in x for s in row.split()],int)
    for level,theme in enumerate((SHALLOWS,DEPTHS_VIOLET,SANCTUARY)):
        bank=[np.array((rgb(theme),rgb(CROWN),rgb(tone))) for tone in (ABYSS,DAWN)]
        for pressure in range(1,4):
            for pitch in range(-pressure,pressure+1):
                palette=bend_lighting(bank[pitch>0],pressure,pitch)
                if pressure==3:
                    palette[[12,13],1]+=level
                    palette[[8,14,28,29],:]+=level//2
                ink=np.clip(palette,0,7) @ colours
                assert ink[6]==ink[22]
                colors.append(ink)
    b.put("trench_keys",colors)
    pressure=(np.arange(33)*3+16)//32
    phase=(np.arange(-32,33)*3+16)//32
    for level,p in enumerate(pressure):
        assert np.max(np.abs(phase[32-level:33+level]))<=p
    b.put("trench_keyrow",pressure*(pressure+1),"u8")
    b.put("trench_pitch",phase+3,"u8")
    # Rows are addressed by terrain height minus eye height. Moving the
    # start pointer slides all planes together. Fractional eye heights use
    # the small number of projection phases below.
    profiles=[]
    for q in range(PHASES):
        for depth in DEPTH:
            fog = np.clip((depth-12)/50,0,1)
            # Eight local stone and water shades through a blue aerial wash.
            shades=[]
            for m,near in enumerate((1,1.75,3,5,7.5,10.8,13,15)):
                if m<6:
                    c=near + (6.2-near)*fog**1.35
                    u=math.floor(c)
                    n=round((c-u)*2)
                    shades.append(0x1111*u+[0,0x0101,0x1111][n])
                elif m==6:
                    # Two hot nibbles between stone edges give each lamp
                    # an inset. Farther out one step of the ray can jump over
                    # the outer wall, so the lamp fades into the haze there.
                    shades.append(0x4cd5 if depth<33 else 0x5656)
                else:
                    shades.append(0x5dd5 if fog<.54 else 0x7dd7 if fog<.75 else 0x7777)
            for i in range(EYE_ROWS):
                projected=round((EYE_BIAS+q/PHASES-i)*FOCUS/depth)
                y2=2*min(ROWS,max(-TOP,projected))
                # Shallow masonry catches a one-pixel vertical shadow.
                # A deeper face dissolves into the water's ordinary ink.
                materials=shades.copy()
                if depth<29 and EYE_BIAS+q/PHASES-i<=2.25:
                    materials[2:5]=[0x2333,0x4555,0x6777]
                if depth<=DEPTH[SHARED-1]:
                    assert all(((ink>>n)&15)<15 for ink in materials for n in (0,4,8,12))
                profiles.extend([(ink<<16)|(y2&65535) for ink in materials])
    assert 4*(len(DEPTH)-1)<=127
    for q in range(64):
        rise=lambda h,d: max(-TOP, round((q/PHASES-h)*FOCUS/d))
        for i in range(SHARED,len(DEPTH)):
            assert rise(0,DEPTH[i-1])-rise(15,DEPTH[i])<=52
        assert 36+rise(0,DEPTH[-1])<=FOG_ROWS
    # Each world cell addresses its own complete strip of depths. The
    # displacement byte in MOVE.L selects the appropriate depth directly.
    by_surface=np.asarray(profiles).reshape(PHASES,len(DEPTH),EYE_ROWS,MATERIALS)
    b.put("trench_lens",by_surface.transpose(0,2,3,1),"u32")


def skyline(b):
    """The far wall of the caldera, with a tide mark below the arches."""
    rng=np.random.default_rng(451)
    y,x=np.mgrid[:FOG_ROWS,:FINE]
    c=np.full_like(x,6)
    bank=(3*np.sin(x*.025)+1.5*np.cos(x*.063)+2*np.sin(x*.041))
    c[y>17+bank]=5
    c[y>26+bank]=4
    c[y>36+bank]=3
    # Soft lights touch the jagged cliffs across the gorge.
    for i in range(170):
        xx=rng.integers(FINE)
        w=rng.integers(3,10)*2
        yy=rng.integers(7,22)
        key=yy<15
        c[yy:26,xx:xx+w]=4 if key else 5
        c[yy+1:28,xx:xx+w//2]=5 if key else 4
        c[yy-2:27,xx+3:xx+6]=5 if key else 4
        if rng.random()<.3:
            c[yy:yy+6,xx+3:xx+4]=7
    # Two old stair cities either side of the main gate. These are angular
    # geometry behind the heightfield, drawn once into a cylindrical texture.
    for xx in (45,360,485,704,809,1110,1390):
        n=rng.integers(4,8)
        for j in range(4):
            w=15+11*j
            xx0=max(0,xx-w)
            yy=n+j*4
            c[yy:yy+5,xx0:xx+w]=4
            c[yy:yy+1,xx0:xx+w]=7
            c[yy+1:yy+2,xx0+2:xx+w-1]=5
            c[yy+2:yy+4,xx0+1:xx+w:6]=6
        c[2:n+1,xx-3:xx+3]=5
        c[2:n+1,xx-3:xx-1]=8
        c[4:n+1,xx+9:xx+11]=7
    # Each arch crosses two layers. Its sprite top is set against the
    # far wall. Below the tide line the masonry disappears behind darker
    # water and the moving foreground terrain.
    for k in range(3):
        for xx,w,n in ((10,64,20),(78,64,23),(176,16,24),(217,16,22),
                       (296,64,21),(422,16,24)):
            xx+=512*k
            c[20:n,xx-3:xx+w+3]=0
            for j in range(4):
                u=max(0,xx-5-j*7)
                v=xx+w+5+j*7
                yy=n+3*j
                c[yy:yy+3,u:v]=4-(j>1)
                c[yy,u:v]=6-(j>1)
                c[yy:yy+2,u+2:v:11]=5
    # The first four logical rows meet the solid turquoise at the bottom
    # of the overhead sunbeams. Shift by two pixels to match the fine pan.
    c[:2]=6
    c=np.roll(c,2,axis=1)
    words=c[:,::-1].reshape(FOG_ROWS,AZIMUTH,4) @ np.array([1,16,256,4096])
    words=words[::-1,::-1].T
    b.define("FOG_ROWS",FOG_ROWS)
    b.put("trench_city",np.r_[words,words[:FOV]])


def pack(tile):
    a=np.asarray(tile,dtype=np.uint8)
    return ((a[:,::2]<<4)|a[:,1::2]).tobytes()


def sky():
    # The outer light shafts use shared tiles. A brighter shaft on the
    # right and independent ripples under the sun break the symmetry.
    rng=np.random.default_rng(51)
    y,x=np.mgrid[:80,-176:176]
    d=np.hypot((x+.5)*.54,y*.96)
    a=-np.arctan2(np.abs(x+.5),32+y)
    beams=np.exp(-((x+.5)/121)**2)
    broad=np.exp(-((x+.5)/(28+y*.62))**2)
    c=6+np.exp(-(d/55)**2)*5+1.1*broad
    for wavelength,strength in ((21,1),(39,.78),(61,.73),(112,.66),(192,.36)):
        c+=np.cos(a*wavelength+rng.random()*6.28)*strength*.37*beams
    for _ in range(75):
        alpha=rng.random()*2.68-1.34
        width=.011+rng.random()**3*.07
        level=rng.integers(-2,4)
        c+=level*np.clip(1.05-np.abs(a-alpha)/width,0,1)*beams
    c=6+(c-6)*np.clip((76-y)/22,0,1)
    c+=np.exp(-((a+.61)/.042)**2)*3*np.clip((77-y)/18,0,1)*(x>0)
    c=np.clip(np.rint(c),2,14).astype(int)
    # Both planes show through the holes at different scroll phases.
    for _ in range(190):
        x0=rng.integers(0,352)
        y0=rng.integers(0,14)
        w=rng.integers(3,27)
        h=rng.integers(1,4)
        v=rng.integers(-3,4)
        q=c[y0:y0+h,x0:x0+w]
        q[:]=np.clip(q+v,1,14)
        if rng.random()<.14:q[:]=0
    p=y+.45*np.cos(.24*x)+.7*np.sin(x*.09)
    mist=np.exp(-((x/42)**2+(p/12)**2))
    c=np.maximum(c,np.rint(16*mist**.4)).astype(int)
    for _ in range(57):
        f=rng.integers(-72,73)
        j=rng.integers(0,16)
        z=math.exp(-((f/50)**2+(j/22)**2))
        w=rng.integers(2,17)
        i=170+f
        c[j,i:i+w]=rng.choice((6,12,14,15)) if z>.42 else int(8+z*13)
    c=np.clip(c,0,15)
    c[:16,:128]=c[:16,-1:-129:-1]
    return np.c_[c,np.full((80,160),6)]


def panorama(b):
    patterns=[]
    codes={}
    # Store extra patterns inside name tables. The viewport is always
    # inside the first 48 columns and the first 29 rows on both planes.
    # A name-table row is four patterns, so columns 48..63 hold one each.
    hidden = [4*i+3 for i in range(28)] + list(range(116,128))
    def slot(n):
        if n<95:
            return 1441+n
        if n<223:
            return 1664+n-95
        if n<287:
            return 1984+n-223
        bank,i=divmod(n-287,len(hidden))
        assert bank<2, n
        return 1536+bank*256+hidden[i]
    def sprite(name,parts):
        n=len(patterns)
        b.define(name,slot(n))
        for part in parts:
            height,width=part.shape
            assert not (width%8 or height%8)
            for x in range(0,width,8):
                for y in range(0,height,8):
                    patterns.append(pack(part[y:y+8,x:x+8]))
        assert slot(len(patterns)-1)-slot(n)==len(patterns)-n-1
    split=lambda a:[a[i:i+32] for i in range(0,len(a),32)]
    sprite("TEMPLE",split(fauna.temple()))
    sprite("SPIRE",split(fauna.spire()))
    sprite("CORAL",split(fauna.coral()))
    sprite("SILT",[fauna.lights(i) for i in range(4)])
    patterns.extend([bytes(32)]*(95-len(patterns)))
    sprite("MANTA",[fauna.manta(i) for i in range(4)])
    sprite("CALF",[fauna.calf(i) for i in range(4)])
    def tile(a):
        key=pack(a)
        if key in codes:
            return codes[key]
        number=slot(len(patterns))
        for f in range(4):
            codes[pack(a[::(-1 if f&2 else 1),::(-1 if f&1 else 1)])]=number | f<<11
        patterns.append(key)
        return number
    surface=sky()
    m=np.zeros((32,64), dtype=np.uint16)
    for i in range(10):
        for j in range(64):
            m[i,j]=0x2000 | tile(surface[i*8:i*8+8,j*8:j*8+8])
    for bank in (0,1):
        for j in range(64):
            col=min(j,39) if j<48 else 0
            for i in range(18):
                m[i+10,j]=(0x1000 if i<5 else 0x9000) | (1+bank*720+col*18+17-i)
        for i,k in enumerate(hidden):
            n=287+i+bank*len(hidden)
            if n<len(patterns):
                m.ravel()[k*16:k*16+16]=np.frombuffer(patterns[n],">u2")
        b.put(f"trench_page{bank}",m)
    b.define("TRENCH_TILES",min(287,len(patterns)))
    b.put("trench_patterns",np.frombuffer(b"".join(patterns[:287]),np.uint8),"u8")


def inlay():
    # A half-repeat of the moulding. One vertical flip forms the
    # diamond-shaped knots down the front of a close column.
    stone=np.zeros((24,64),np.uint8)
    detail=stone[:,8:56]
    detail[:,9:42]=[8,5,4,3,1,1,4,6,5,3,2,1,2,3,4,5,4,3,2,1,2,4,5,6,7,4,3,1,3,6,9,10,5]
    detail[0,6:45]=3
    detail[1,6:45]=8
    detail[2,6:45]=6
    detail[3:5,7:44]=3
    detail[4,9:42]=2
    detail[5,8:43]=7
    detail[6,8:43]=1
    detail[2:4,9:12]=7
    detail[2:4,29:34]=6
    detail[1,28:43]=10
    detail[3:5,27:29]=4
    detail[2:5,39:41]=9
    detail[1:4,41:43]=15
    for y in range(7,24):
        x=24
        w=1 if y<14 else min(5,(y-12)//2)
        detail[y,x-w:x+w+1]=1
        detail[y,x-w]=5
        detail[y,x+w]=8
        if w>=3:
            detail[y,x-w+1]=3
            detail[y,x+w-1]=6
        if y>=18:
            h=max(0,(y-18)//2)
            detail[y,x-h:x+h+1]=12
            if y>=20: detail[y,x:x+h+1]=13
            if y>=22: detail[y,x:x+h]=14
            if y==23: detail[y,x]=15
    detail[10:16,11]=6
    detail[7:10,15]=8
    detail[11:18,16]=7
    detail[17:22,36]=4
    detail[11:13,38]=8
    detail[19:,39]=11
    detail[21:,40]=15
    detail[16:19,10]=4
    detail[1:6,17:19]=5
    detail[9:11,33]=9
    return pack(stone)


def arrival(out):
    # The distant shaft has eight different rows. Each horizontal
    # output pair is either one texel repeated or two neighbours.
    # The 68000 expands the arch itself from the existing Trench tiles.
    shaft=np.zeros((8,32),np.uint8)
    shaft[0:3,2:15]=np.array([3,8,6])[:,None]
    shaft[3,3:14]=6
    shaft[4:,3:14]=[8,2,6,3,2,2,3,5,7,4,10]
    shaft[1:3,12:14]=10
    shaft[5,8]=7
    shaft[6:,7:10]=[5,3,8]
    shaft[7,8]=14
    shaft[7,13]=11
    a=np.pad(shaft,((0,0),(8,1)))
    pairs=np.stack((17*a[:,:-1],16*a[:,:-1]+a[:,1:]),axis=-1)
    sill=np.zeros((16,32),np.uint8)
    sill[:]=np.array([2,4,7,10,5,4,3,7,14,10,8,4,6,3,5,2])[:,None]
    sill[2:7,0]=2
    sill[4:6,1:11]=6
    sill[9:15,11]=3
    sill[10:12,23:28]=11
    sill[6:10,0:4]=4
    sill[6,2]=8
    sill[4:6,17:30]=5
    sill[6:7,23:29]=9
    sill[8,1:3]=12
    sill[9,1:3]=15
    sill[14:16,23:28]=3
    border=b"".join(pack(sill[y:y+8,x:x+8]) for x in range(0,32,8) for y in (0,8))
    face="001 001 102 113 124 135 146 056 166 277 477 577 502 734 764 777"
    to_rgb=lambda s:np.array([list(x) for x in s.split()],int)
    old,new=map(to_rgb,(SANCTUARY[1],face))
    v=np.arange(1,9)[:,None,None]/8
    tunnel=np.rint(old+v*(new-old)).astype(int)@[2,32,512]
    payload=pairs.tobytes()+border+inlay()+tunnel.astype(">u2").tobytes()
    assert len(payload)==8*80+256+24*32+8*32
    save(out/"portico.bin",payload)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    b=Table()
    h,c=ocean()
    assert c.min()>=0 and c.max()<MATERIALS and h.max()<=15
    cells=(h*MATERIALS+c)*(4*len(DEPTH))
    assert cells.min()>=0 and cells.max()<=32767
    b.put("trench_reef",cells)
    ray_tables(b)
    lighting(b)
    skyline(b)
    panorama(b)
    b.save(args.out)
    arrival(args.out)


if __name__=="__main__":
    main()
