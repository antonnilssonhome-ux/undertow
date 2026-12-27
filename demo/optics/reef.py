"""Original procedural environments for the orrery in UNDERTOW."""
import math
import numpy as np


# Four CRAM lines. The glass moon has both warm and cool highlights so a
# reflected satellite can use the same material colours as its original.
PAL = [
    "001 002 012 013 014 024 025 035 046 057 103 203 303 414 425 546",
    "001 001 012 013 024 035 046 057 177 377 214 415 625 737 767 777",
    "001 001 002 013 024 035 046 067 377 577 203 414 624 744 765 777",
    "001 101 202 203 304 415 525 636 747 767 213 414 624 744 765 777"
]

CORAL = [
    "001 102 103 203 213 314 414 524 635 746 103 203 303 414 525 636",
    "001 101 102 203 314 425 546 657 767 777 214 415 625 737 767 777",
    "001 101 102 203 214 325 436 657 767 777 220 410 620 742 765 777",
    "001 100 200 310 520 630 742 753 764 776 213 414 624 744 765 777"
]

PHOSPHOR = [
    "001 001 012 022 023 033 044 055 066 077 103 203 313 424 535 646",
    "001 001 012 022 033 044 066 077 377 777 214 415 625 737 767 777",
    "001 001 012 023 034 045 056 077 377 677 203 414 624 744 765 777",
    "001 101 202 303 404 515 626 737 757 767 213 414 624 744 765 777"
]

ABYSS = [
    "001 002 012 023 033 043 054 165 375 674 103 303 414 625 746 777",
    "001 001 012 023 033 044 055 165 375 676 214 415 625 737 767 777",
    "001 001 012 023 034 054 165 275 476 777 302 513 724 745 776 777",
    "001 102 203 305 414 625 736 747 767 777 203 414 624 744 765 777",
]
CROWN = [
    "001 102 113 214 315 426 527 747 767 777 103 203 315 426 637 767",
    "001 002 014 025 035 046 067 277 477 777 315 525 736 757 767 777",
    "001 002 014 024 036 057 167 377 577 777 413 625 736 756 775 777",
    "001 201 302 503 623 734 754 765 776 777 213 414 624 744 765 777"
]
DAWN = [
    "001 102 203 304 414 624 735 754 765 777 214 314 425 636 747 777",
    "001 002 014 025 036 046 057 267 477 777 513 715 737 757 767 777",
    "001 002 103 214 315 426 537 747 767 777 410 620 742 763 776 777",
    "001 101 201 410 620 731 752 764 776 777 213 414 624 744 765 777"
]


def palettes(blob):
    colors = []
    for theme in (PAL,CORAL,PHOSPHOR):
        p = np.array([list(rgb) for line in theme for rgb in line.split()], dtype=np.int16)
        for level in range(8):
            pp = p.copy()
            pp[6:10,1] += (level>=5)
            pp[[20,21,22,23,24,29,30,39,40,44,45,46,54,55,56,60,61,62],:] += level//6
            pp[[18,19,29,33,34,35,46,56,57],2] += level//4
            colors.append(np.clip(pp, 0,7) @ np.array([2,32,512]))
    blob.emit("optic_pal", np.asarray(colors, dtype=">u2").tobytes(), "u16")
    # Three pressure rows hold 3, 5 and 7 pitch colours. The centre of
    # row p lies at p*(p+1)-1. Store pitch biased by 3 as an unsigned byte.
    rgb=lambda x:np.asarray([list(s) for row in x for s in row.split()],int)
    colors=[]
    for level,theme in enumerate((PAL,CORAL,PHOSPHOR)):
        for pressure in range(1,4):
            for pitch in range(-pressure,pressure+1):
                p=3-pressure
                tone=rgb(DAWN if pitch>0 else ABYSS)
                mix=rgb(theme)*p+rgb(CROWN)*(pressure-abs(pitch))+tone*abs(pitch)
                pal=np.rint(mix/3).astype(int)
                if pressure==3:
                    pal[[6,7,8,21,22,23,29,39,40,44,45,54,55,56,60,61],:]+=level//2
                    pal[[18,19,29,33,34,35,46,56,57],2]+=level>0
                colors.append(np.clip(pal,0,7) @ np.array([2,32,512]))
    blob.emit("optic_keys", np.asarray(colors, dtype=">u2").tobytes(), "u16")
    pressure=(np.arange(33)*3+16)//32
    phase=(np.arange(-32,33)*3+16)//32
    for level,p in enumerate(pressure):
        assert np.max(np.abs(phase[32-level:33+level]))<=p
    blob.emit("optic_keyrow",(pressure*(pressure+1)).astype("u1").tobytes())
    blob.emit("optic_pitch",(phase+3).astype("u1").tobytes())


def sparkles(blob):
    tiles = []
    def sprite(pixels):
        for xx in range(0,pixels.shape[1],8):
            for yy in range(0,pixels.shape[0],8):
                a = pixels[yy:yy+8,xx:xx+8].astype(np.uint8)
                tiles.append(((a[:,::2]<<4) | a[:,1::2]).tobytes())
    for side in (16,8):
        y,x = np.mgrid[:side,:side]-side//2
        x,y = np.abs(x),np.abs(y)
        for k in range(8):
            reach = (k+1)*side/16
            l = np.maximum(0,reach-np.maximum(x,y)-np.minimum(x,y)**1.5*2)
            c = np.where(l>0, 7,0)
            c = np.where(l>.8, 8,c)
            c = np.where(l>1.3,15,c)
            c = np.where((x==y)&(x<reach*.42),15,c)
            sprite(c if k else np.zeros_like(c))
    for j in range(3):
        yy,xx=np.mgrid[:8,:8]-3
        for k in range(8):
            d = xx*xx+(yy+j)**2
            c = np.where(d < .6+.45*k, 4+j,0)
            if j==1:
                c = np.where((xx==0)&(yy>0)&(yy<1+k//2),5,c)
            if j==2:
                c = np.where((xx==0)&(yy>0)&(yy<2+k//2),13,c)
                c = np.where((yy<0)&(yy>-3)&(abs(xx)<1+k//4),14,c)
            c = np.where(d==0,7 if k<5 else 15,c)
            sprite(c)
    assert len(tiles)==64
    blob.emit("optic_stars",b"".join(tiles))
    arc = np.arange(512)*math.tau/256
    dx = np.rint(12*np.sin(arc)+5*np.cos(arc*2))
    blob.emit("optic_drift", dx.astype(">i2").tobytes(),"s16")


def environment(material, rows, cols):
    # Theta advances by one polar row over a full turn. Two guard rings
    # allow the camera and local light rig to rotate across the meridian.
    i = np.arange(-2*cols,(rows+2)*cols)
    theta = np.clip(i/cols/rows,0,1)*math.pi
    phi = (i%cols)*(math.tau/cols)
    nx = np.cos(phi)[:,None]*np.sin(theta[:,None]*.5) + np.array([-.5,.5])/(28 if material else 64)
    ny = np.sin(phi)[:,None]*np.sin(theta[:,None]*.5)
    nz = np.sqrt(np.clip(1-nx**2-ny**2,0,1))
    x = 2*nx*nz
    y = 2*ny*nz
    z = 2*nz**2-1
    az = np.arctan2(x,z)
    v = y + .045*x
    h = np.clip(-v,0,1)
    if not material:
        sky = np.interp(h, [0,.08,.28,.50,.70,.9,1], [9,8,6,5,3.8,2,1])
        sky += (.65*np.cos(az*7+h*3)+.45*np.cos(az*13-h*4))*np.sin(h*math.pi)
        sky += 2.8*np.exp(-np.square((h-.58-.12*np.sin(az*3))/.065))
        sky = np.clip(np.rint(sky),1,9)
        # A strip of amber light passes over the shoulder of the sky.
        sail = np.abs(h-.75-.11*np.cos(az*2+.6))
        sky = np.where((sail < .09) & (x > -.06), 11+np.rint((.09-sail)*35), sky)
        # A real plane mirrored through the surface. Keep only the wide
        # specular stripe near the horizon, where grid frequencies diverge.
        d = (1.45-ny) / np.maximum(v,.03)
        fx = (nx + d*x)*.68
        fz = (nz + d*z)*.68
        grid = np.minimum(np.abs((fx+.5)%1-.5), np.abs((fz+.5)%1-.5))
        a = (np.floor(fx)+np.floor(fz)) % 2
        floor = np.rint(1.0 + a*2.7 + 1.65*(1-v))
        floor = np.where(grid<.045, 6+(v>.7), floor)
        floor = np.where(v<.29, np.rint(3 + 2.3*np.cos(v*68)), floor)
        floor = np.where(v<.16, 10+np.rint((.16-v)*29), floor)
        floor = np.where(v<.04, 15, floor)
        floor = np.where((v>.36)&(np.abs(fz-1.0)<.09)&(x>-.5),13, floor)
        c = np.where(v<0,sky,floor)
        c = np.where(nz<.35, np.maximum(c, np.rint(9-16*nz)),c)
        c = np.where(nz<.18, 8, c)
        c = np.where((nz<.25) & (x>.03) & (y>0), 14, c)
    else:
        # Blow-outs, a dark limb and a hot interference band on each lens.
        # The palettes differ. Both have a ten-level lightness ramp.
        u = np.clip(.46*nz-.42*nx-.55*ny,0,1)
        c = 1+np.rint(6*u)
        band = np.abs(v-.03-.07*np.sin(3*az))
        c = np.where(v>.11,c+1,c)
        c = np.where(v<-.2,c+1,c)
        c = np.where(band<.14, 8,c)
        c = np.where(band<.065, 9,c)
        c = np.where(np.abs(v-.62)<.05, 7,c)
        c = np.where(nz<.4, np.maximum(c, np.rint(10-12*nz)),c)
        c = np.where(nz<.22, 9,c)
    # A long softbox, two more strips, and a point light on the right.
    shine = ((nx+.38-ny*.27)/.32)**2 + ((ny+.53+nx*.14)/.18)**2
    c = np.where(shine<1, 8,c)
    c = np.where(shine<.48,15,c)
    c = np.where(((nx+.75)/.082)**2+((ny-.10)/.31)**2<1,8,c)
    c = np.where(((nx-.52)/.13)**2+((ny+.32)/.055)**2<1,15,c)
    pair = np.clip(c,1,15).astype(np.uint8)
    return (pair[:,0]*16+pair[:,1]).reshape(rows+4,cols)


def sky():
    rng = np.random.default_rng(501)
    y, x = np.mgrid[:168,:128]
    light = np.interp(y,[0,16,42,70,94,126,150,168],[3,4,3,2,2,4,7,9])
    beams = np.cos(x*.110+y*.014)+.46*np.cos(x*.197+y*.022)
    light += np.maximum(0,beams)*(2.2*(1-y/180))
    light += np.cos(x*.06+y*.1)*np.clip(1-y/54,0,1)
    ripple = np.sin(.8*y+.34*np.sin(x*.15))+np.cos(.2*x-.6*y)
    light += np.clip(1-y/20,0,1)*np.maximum(0,ripple)*1.5
    dith = ((x^y)&1)*.52-.26
    strip = np.clip(np.rint(light+dith),1,9).astype(np.uint8)
    strip = np.concatenate((strip,strip[:,::-1]),axis=1)
    for px,py in rng.integers([0,5],[256,150],(100,2)):
        strip[py,px] = max(strip[py,px], rng.integers(5,10))
    return np.tile(strip, (1,2))


def floor():
    y, x = np.mgrid[0:56,0:128]
    z = 130/(y+3)
    v = (128-x)*z/130
    hot = 6*np.exp(-y/6)
    grid = np.minimum(np.abs((v+.5)%1-.5), np.abs((z+.5)%1-.5))
    checker = (np.floor(v)+np.floor(z))%2
    a = 1.4+checker*1.45+hot
    b = np.where(grid<.04,4+(y<23)*1.6,0)
    b = np.where(y<7,3+hot+.9*np.cos(y*4+x*.18),b)
    b = np.where(y==0,9,b)
    b = np.where((y==10)|(y==26), 5,b)
    # Gaps in the water interrupt the reflected glass and let the
    # foreground glints pass over it without touching the actual sphere.
    b = np.where((y%5==1)&(np.sin(x*.09-y*.46)>-.1), 2,b)
    def mirror(layer):
        strip = np.clip(np.rint(layer),0,9).astype(np.uint8)
        return np.tile(np.concatenate((strip,strip[:,::-1]),axis=1), (1,2))
    return mirror(a), mirror(b)


def skyline():
    # A reef of submerged Art Deco towers.
    rng = np.random.default_rng(106)
    image = np.zeros((224,512), np.uint8)
    for layer in (2,1):
        for _ in range(66):
            cx = rng.integers(8,504)
            w = rng.integers(2,7)
            h = rng.integers(5,36) if layer == 2 else rng.integers(4,23)
            y0 = 168-h
            image[y0:168,cx-w:cx+w] = layer+1
            image[y0:168,cx-w:cx-w+1] = 4+layer
            image[y0:y0+1,cx-w:cx+w] = 4+layer
            image[y0:y0+h//3, cx+w-2:cx+w] = layer
            if w > 3:
                image[y0-3:y0,cx-3:cx+3] = layer+1
                image[y0-8:y0,cx] = layer+3
                image[y0-9,cx] = 12+(cx&1)
            if layer==1:
                image[y0+2:168:4,cx-w+2:cx+w:3] = 5+(h%3)
                image[162:164,cx-w:cx+w] = 1
    image[166:168,:] = 1
    return image


def scenery(blob):
    # Pack original backgrounds and sparkle patterns into the gaps left by
    # the two banks of sphere sprites.
    under, glass = floor()
    back = np.vstack((sky(),under))
    front = skyline()
    front[168:] = glass
    pattern, codes = [], {}
    def pack(a):
        return ((a[:,::2]<<4) | a[:,1::2]).tobytes()
    def tile(a):
        if not a.any():
            return 0
        key = pack(a)
        if key in codes:
            return codes[key]
        off = len(pattern)
        n = 769+off if off < 767 else 1664+off-767 if off<895 else 1984+off-895
        for flip in range(4):
            b = a[::(-1 if flip&2 else 1), ::(-1 if flip&1 else 1)]
            codes[pack(b)] = n | flip<<11
        pattern.append(key)
        return n
    for name,pal,image in (("optic_front",1,front),("optic_back",0,back)):
        m = np.zeros((32,64), dtype=">u2")
        for y in range(28):
            for x in range(64):
                piece = image[8*y:8*y+8,8*x:8*x+8]
                code = tile(piece)
                pri = (0x8000 if y >= 21 and pal else 0)
                m[y,x] = (code | pal<<13 | pri) if code else 0
        blob.emit(name, m.tobytes(), "u16")
    assert len(pattern)<=895, len(pattern)
    blob.define("OPT_NTILES",len(pattern))
    blob.emit("optic_tiles",b"".join(pattern))
    sparkles(blob)
