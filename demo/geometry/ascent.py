"""Reprise art. The eight shaft depths, dawn and both water surfaces share
one VDP tile dictionary. Only map rows change during the breach."""
import math
import random
import numpy as np
from PIL import Image,ImageDraw

from environment import colors,md,words,pack,pattern_bytes,BEACONS,CARAPACE

STEEL=[
    "000","001","012","013","124","235","346","457",
    "667","047","077","477","411","722","743","765"
]
FLOOD=[
    "000","001","002","003","013","024","035","046",
    "056","066","077","277","477","567","667","777"
]
DAWN=[
    "000","112","123","224","235","346","446","546",
    "646","745","754","764","765","775","776","777"
]
CLOUD=[
    "000","101","112","223","324","434","544","634",
    "744","753","754","764","765","775","776","777"
]
CHROME=[
    "000","001","112","213","324","435","645","776",
    "312","523","634","754","764","775","477","236"
]


def elevator():
    # Every vertical articulation sits inside a complete 16-pixel column.
    # Pairs that carry wider pipes share a speed and an axial phase.
    canvas=Image.new("L",(160,256),1)
    d=ImageDraw.Draw(canvas)
    def rect(l,t,r,b,c):
        d.rectangle((l,t,r,b),fill=c)
    def path(seq,c):
        d.line(seq,fill=c)
    def mast(x,colors):
        for i,col in enumerate(colors):
            rect(x+i,0,x+i,255,col)

    mast(0,[3,2,2,4,5,4,1,1,2,1,3,4,2,1,1,2,
            3,4,3,3,2,2,1,2,3,1,1,5,4,2,1,1])
    for y in range(-128,256,128):
        # Nearest lifting rail, thick shutters, recessed emergency lamps.
        rect(15,y+9,26,y+61,1)
        rect(17,y+14,24,y+55,12)
        rect(19,y+15,22,y+54,13)
        rect(20,y+16,20,y+53,15)
        for t in (23,33,43):
            rect(16,y+t,25,y+t+1,1)
        for t in (5,64,100):
            rect(11,y+t,28,y+t+2,1)
            rect(12,y+t,28,y+t,5)
        for k in range(7):
            t=70+4*k
            path([(16,y+t+3),(21,y+t)],14)
            path([(16,y+t+4),(21,y+t+1)],13)
        for t in (0,106):
            rect(0,y+t,30,y+t+8,1)
            rect(0,y+t+1,29,y+t+5,3)
            rect(0,y+t+1,27,y+t+1,5)
            rect(17,y+t+2,27,y+t+4,2)
            rect(23,y+t+3,26,y+t+3,10)
        rect(9,y+8,11,y+105,2)
        rect(10,y+11,10,y+89,4)
        rect(10,y+11,10,y+36,7)
    # Intermediate rails and a bright vertical slit behind them.
    mast(32,[2,3,4,3,1,3,4,6,9,10,11,11,10,9,6,4,
             1,1,2,3,4,2,1,1,1,2,3,2,1,1,3,4])
    for y in range(-64,256,64):
        rect(34,y+19,50,y+30,2)
        rect(37,y+20,46,y+22,4)
        rect(34,y+26,49,y+26,1)
        rect(39,y+28,44,y+30,6)
        for k in range(4):
            rect(51,y+k*12+3,59,y+k*12+10,1)
            rect(53,y+k*12+5,57,y+k*12+5,5)
            rect(54,y+k*12+7,56,y+k*12+7,4)
        d.polygon([(34,y+57),(57,y+48),(62,y+48),(62,y+52),
                   (35,y+63)],fill=2)
        path([(34,y+57),(57,y+48),(62,y+48)],5)
        path([(36,y+58),(56,y+50)],4)

    mast(64,[1,1,4,5,2,2,1,1,2,4,4,2,3,5,6,4])
    mast(80,[2,1,1,3,1,1,2,1,2,4,5,4,3,2,2,2])
    for y in range(-64,256,64):
        rect(68,y+9,76,y+42,1)
        rect(70,y+11,74,y+40,12)
        rect(71,y+11,72,y+38,13)
        rect(71,y+12,71,y+38,14)
        rect(67,y+20,77,y+21,1)
        rect(64,y+49,79,y+54,3)
        rect(65,y+50,78,y+50,1)
        rect(67,y+51,72,y+51,6)
        rect(81,y+13,94,y+39,2)
        for t in range(4):
            rect(82,y+16+6*t,84,y+16+6*t,6)
            rect(85,y+16+6*t,91,y+16+6*t,3)
        rect(83,y+43,84,y+56,9)
        rect(83,y+45,83,y+50,11)

    # The far wall opens into a hazy light well with few hard contours.
    mast(96,[17+c for c in [1,2,2,3,5,4,3,2,2,2,2,3,2,1,0,1]])
    mast(112,[17+c for c in [2,2,3,4,4,5,7,5,4,3,3,2,3,5,4,5]])
    mast(128,[17+c for c in [4,5,5,6,6,6,6,7,7,8,7,6,6,5,5,5]])
    mast(144,[17+c for c in [6,6,7,8,7,7,7,8,8,8,8,9,8,8,8,8]])
    for y in range(-128,256,128):
        rect(98,y+12,104,y+75,18)
        rect(101,y+14,101,y+58,20)
        for t in (12,14,16,18):
            rect(108,y+t,110,y+t,24)
        rect(98,y+104,106,y+109,20)
        rect(99,y+105,103,y+106,23)
        rect(116,y+21,120,y+40,22)
        rect(118,y+25,119,y+38,27)
        rect(129,y+59,130,y+84,23)
        rect(136,y+15,138,y+22,25)
        rect(150,y+10,151,y+42,25)
    half=np.array(canvas)
    full=np.concatenate([half,half[:,::-1]],axis=1)
    full=np.concatenate([full,full[:,0:192]],axis=1)
    cells=full.reshape(32,8,64,8).transpose(0,2,1,3).reshape(-1,8,8)
    return cells&15,(cells[:,0,0]>>4)


def noise(w,h,rng):
    n=rng.uniform(-1,1,(h,w)).astype(np.float32)
    smooth=Image.fromarray(n).resize((512,128),Image.Resampling.BICUBIC)
    return np.array(smooth)


def day():
    y,x=np.mgrid[0:128,0:512]
    sun_x,sun_y=251,88
    r=np.hypot(x-sun_x,y-sun_y)
    rng=np.random.default_rng(907)
    light=2.6+7.6*(y/128)**.82 + 3.8*np.exp(-r**2/102**2)
    angles=np.arctan2(y-sun_y,x-sun_x)
    light+=np.clip(1.-r/200,0,1)*(
        np.sin(12*angles)+.4*np.sin(29*angles)+.3*np.cos(37*angles))*.52
    light+=.35*np.clip(1.-r/120,0,1)
    light+=.16*noise(13,5,rng)
    sky=np.clip(np.rint(light),2,14).astype(np.int16)
    sky[r<35]=14
    sky[r<33]=15
    # Thin warm vapour above the sea.
    for i in range(36):
        cx=int(rng.integers(30,450))
        cy=int(rng.integers(86,125))
        span=int(rng.integers(9,65))
        sky[cy,cx:cx+span]=np.maximum(sky[cy,cx:cx+span],rng.integers(10,14))

    # Signed fields of overlapping ellipses let the sun light the banks
    # from behind. Octaves of noise break the rim into small billows.
    def bank(lumps,scale,dim):
        nonlocal sky
        h=noise(26,13,rng)+.56*noise(56,24,rng)+.28*noise(119,61,rng)+.14*noise(256,126,rng)
        solid=np.ones_like(h)*-100
        for cx,cy,sx,sy in lumps:
            d=np.hypot((x-cx)/sx,(y-cy)/sy)
            solid=np.maximum(solid,sy*(1-d))
        solid+=h*scale
        rgb=4.2 + 5.6*np.exp(-r*r/175**2) + 2.8*noise(15,9,rng) + 2*h
        rgb+=6.2*np.exp(-np.maximum(solid,0)/3.7)
        rgb-=np.clip(solid/12,0,1)*1.8
        idx=np.clip(np.rint(rgb-dim),2,15).astype(np.int16)+16
        sky=np.where(solid>0,idx,sky)
    bank([(35,63,88,16),(78,58,39,19),(112,73,71,13),
          (153,77,34,11),(187,83,27,6),(213,84,21,2.4),
          (106,54,21,9),(408,67,81,18),(370,71,34,15),
          (354,75,60,8),(322,70,25,6),(289,79,31,2)],
         4,-.7)
    bank([(0,67,82,48),(42,55,47,38),(91,48,35,25),
          (124,48,28,16),(149,49,21,9),(162,55,13,5),
          (67,27,42,19),(462,35,64,28),(420,41,38,21),
          (404,54,57,20),(359,54,30,11),(338,61,23,4),
          (490,32,55,51),(387,53,28,15)],6,.8)
    bank([(20,121,68,31),(77,109,54,20),(139,115,42,13),
          (180,120,36,7),(315,121,41,7),(363,115,58,12),
          (392,105,22,17),(426,116,72,22),(479,110,66,34)],
         3,3)
    sky[126]=12
    sky[127]=14
    cloud=colors(CLOUD)
    translate=np.argmin(((colors(DAWN)[:,None]-cloud[None])**2).sum(-1),axis=1)
    data=sky.astype(np.uint8)
    cells=data.reshape(16,8,64,8).transpose(0,2,1,3).reshape(-1,8,8).copy()
    pal=(cells.max(axis=(1,2))>15).astype(int)
    remap=np.r_[translate,np.arange(16)].astype(np.uint8)
    cells[pal>0]=remap[cells[pal>0]]

    # The ocean itself uses horizontal strips of warm and cool ink. A
    # second, independently moving reflection will come from live polygons.
    y,x=np.mgrid[0:128,0:512]
    glints=np.zeros((128,512),dtype=np.float32)
    for i in range(128):
        q=i/128
        a=1.8+3.4*(1-q)
        b=np.arange(512)
        g=rng.normal(size=46)
        chords=np.interp(b,np.linspace(0,511,len(g)),g)
        offset=(8+q*15)*math.sin(i*.72)+rng.normal()*(3+q*10)
        r=np.abs(b-sun_x+offset)
        glow=np.exp(-(r/62)**2)
        glints[i]=a+1.6*chords+glow*8.5+2*np.exp(-i/7)
        for _ in range(14):
            x0=int(rng.normal(sun_x,54))
            glints[i,max(x0,0):max(0,x0+int(rng.uniform(3,14)))]+=rng.integers(-2,6)
    sea=np.clip(np.rint(glints),1,15).astype(np.uint8)
    sea[0]=14
    water=sea.reshape(16,8,64,8).transpose(0,2,1,3).reshape(-1,8,8)
    return np.concatenate([cells,water]), np.r_[pal,np.ones(1024,dtype=int)]


def shared_sky():
    """Extend Ascent's sky upward so the last bar can tilt into space."""
    cells,pal=day()
    daylight=cells[:1024].reshape(16,64,8,8).transpose(0,2,1,3).reshape(128,512)
    daypal=np.repeat(np.repeat(pal[:1024].reshape(16,64),8,axis=0),8,axis=1)
    daylight=daylight.astype(int)+daypal*16
    data=np.zeros((384,512),int)
    data[252:380]=daylight
    data[380:]=13
    y,x=np.mgrid[:252,:512]
    rng=np.random.default_rng(802)
    spine=94+.38*(x-256)+18*np.cos(x*.021)
    warp=6*np.sin(x*.085-y*.16)+4*np.sin(.22*x+y*.17)
    nebula=np.exp(-((y-spine+warp)/22)**2)
    dust=.72+.35*np.sin(x*.023-y*.11)+.2*np.cos(x*.135-y*.15)
    field=1+.6*(y/252)**2+nebula*dust*2.7
    field+=.19*np.sin(.018*x+.032*y)+.16*np.cos(.027*x-.043*y)
    mix=np.clip((y-208)/44,0,1)
    field=field*(1-mix)+np.clip(daylight[0]&15,2,6)*mix
    data[:252]=np.clip(np.rint(field),1,6)
    for _ in range(290):
        x0=rng.integers(0,512)
        y0=rng.integers(0,225)
        data[y0,x0]=rng.integers(6,15)
    # Reduce the lower cloud palette to one bank per hardware tile.
    tiles=data.reshape(48,8,64,8).transpose(0,2,1,3).reshape(-1,8,8)
    pal=(tiles.max((1,2))>15).astype(int)
    translate=np.argmin(((colors(DAWN)[:,None]-colors(CLOUD)[None])**2).sum(-1),axis=1)
    # Every tile touching the white disc shares a single eclipse ink.
    # Ascent can use either cloud or sky white at that edge. Here their
    # hues separate sharply at the fourth bar.
    y,x=np.mgrid[:384,:512]
    d=np.hypot(x-251,y-340)
    radius=d.reshape(48,8,64,8).transpose(0,2,1,3).reshape(-1,8,8)
    near=radius.min((1,2))<35
    back=np.argmin(((colors(CLOUD)[:,None]-colors(DAWN)[None,:15])**2).sum(-1),axis=1)
    tiles[near]=np.r_[np.arange(16),back][tiles[near]]
    tiles[radius<35]=14
    tiles[radius<33]=15
    pal[near]=0
    tiles[pal>0]=np.r_[translate,np.arange(16)][tiles[pal>0]]
    for a in (tiles,pal):
        m=a.reshape((48,64)+a.shape[1:])
        m[:,:7]=m[:,7:14]
        m[:,60:]=m[:,56:60]
        m[:]=np.roll(m,16,axis=0)
    bitmap,index,flip=pack(tiles.astype(np.uint8),pal,896,[DAWN[:15]+["070"],CLOUD])
    # Reserve transparency exclusively for the solar aperture.
    bitmap[bitmap==0]=1
    used=np.unique(index[pal==0])
    bitmap[used]=np.where(bitmap[used]==15,0,bitmap[used])
    # Put every pattern needed on the way out of the shaft first.
    # This permutation preserves every pixel of the Daybreak atlas.
    layout=np.roll(index.reshape(48,64),-16,axis=0)
    active=np.unique(layout[31:,8:56])
    order=np.r_[active,np.setdiff1d(np.arange(len(bitmap)),active)]
    assert len(active)<=680
    index=np.argsort(order)[index]
    names=0x8000 | (512+index) | (flip.astype(int)<<11) | ((2+pal)<<13)
    names=np.roll(names.reshape(48,64),-16,axis=0)
    return bitmap[order],names,rng


def surface():
    # The visible sea ends 92 pixels below the horizon. Spend the whole
    # dictionary on those twelve rows. Its banks are in surface.h.
    water=np.r_[1192:1280,1392:1408,1456:1472,1488:1504,1648:1664,1777:1792]
    cells,pal=day()
    cells=cells[1024:1792].reshape(12,64,8,8)
    cells[:,:8]=cells[:,8:16]
    cells[:,56:]=cells[:,48:56]
    ocean,refs,rot=pack(cells.reshape(-1,8,8),pal[1024:1792],len(water),[DAWN,CLOUD])
    sea=(water[refs] | (rot.astype(int)<<11) | 0x4000).reshape(12,64)
    assert len(water)==167
    return pattern_bytes(ocean).ljust(32*len(water),bytes(1)),sea


def exposition():
    # The second polygon bank finishes at 448. The shaft continues at
    # F800, where the departing glider can later use a single small bank.
    shaft=np.r_[449:512,1984:2048]
    c,p=elevator()
    b,i,f=pack(c,p,len(shaft),[STEEL,FLOOD])
    below=(shaft[i] | (f.astype(int)<<11) | ((p.astype(int)+1)<<13)).reshape(32,64)
    sky,names,_=shared_sky()
    # The viewport begins halfway through the first shared row. Keep
    # the sun's aperture, with the VDP backdrop supplying its white.
    ceiling=names[31:].copy()
    ceiling[:,:8]=ceiling[:,8:16]
    ceiling[:,56:]=ceiling[:,48:56]
    ceiling-=0xa000
    assert (ceiling&2047).max()<1192
    water,sea=surface()
    above=np.roll(np.vstack((sea,sea[-3:],ceiling)),-12,axis=1)
    art=pattern_bytes(b).ljust(32*len(shaft),bytes(1))
    assert len(shaft)==127
    return art+words(below)+words(above),pattern_bytes(sky[:680]),water


def emit(out,write,lamps):
    scene,sky,water=exposition()
    write(out/"ray_lift.bin",scene)
    write(out/"ray_sun.bin",sky)
    write(out/"ray_tide.bin",water)

    rim=colors(CARAPACE+STEEL+FLOOD+BEACONS)
    heat=rim.copy()
    heat[16:32]=colors([
        "000","001","102","212","313","423","534","645",
        "757","612","732","765","413","714","733","775"])
    heat[32:48]=colors([
        "000","001","102","112","212","313","413","523",
        "623","733","743","754","765","775","776","777"])
    shore=colors(CARAPACE+DAWN+CLOUD+CHROME)
    shore[:16]=colors([
        "001","001","112","223","334","445","656","777",
        "312","523","734","754","776","077","157","035"])
    # The light well turns pale blue as the ray breaks the surface.
    glare=shore.copy()
    glare[16:48]=colors([
        "000","235","245","356","456","467","567","567",
        "677","367","477","577","546","657","767","777",
        "000","145","245","255","356","357","457","467",
        "567","577","677","677","777","777","777","777"])
    glare[48:]=colors(BEACONS)
    grades=[]
    stages=(heat,rim,glare,shore)
    for n in range(25):
        i=min(2,n//8)
        u=n-8*i
        for beat in range(4):
            c=np.rint((stages[i]*(8-u)+stages[i+1]*u)/8)
            if beat>=1:
                c[[9,10,26,45,57,58],1]+=1
            if beat>=2:
                c[[6,23,24,30,31,42,44,55,61],1]+=1
            if beat==3:
                c[[10,11,26,27,42,44,45,59],2]+=1
            grades+=md(np.clip(c,0,7))
    write(out/"ray_lit.bin",words(grades))
    # Blue sky replaces the peach undertone in the metal. Turn the
    # warning lamps into white glints without touching the actual sun.
    before=shore.reshape(4,16,3)[[0,3]].reshape(32,3)
    after=colors([
        "001","112","113","123","225","235","345","577",
        "223","225","346","367","776","077","157","035",
        "000","112","123","224","235","346","446","776",
        "224","335","456","667","777","577","477","236"])
    air=[]
    for k in range(1,9):
        air+=md(np.rint(((8-k)*before+k*after)/8))
    write(out/"ray_air.bin",words(air))

    rng=random.Random(301)
    # Four layers of pressure streaks. The same particles glint along
    # the water when the ray escapes.
    plasma=[]
    for i in range(24):
        x=rng.randint(8,312)
        y=rng.randint(0,255)
        size=i%4
        base=0xe000 if size==3 else 0x6000
        tile=lamps["STREAK"]+8*4 if size==3 else lamps["MOTE"]+size*2
        chain=(0x500 if size==3 else 0)+(21+i if i<23 else 0)
        plasma.extend([2+size*3,y,chain,base|tile,x+124])
    write(out/"ray_plasma.bin",words(plasma))
