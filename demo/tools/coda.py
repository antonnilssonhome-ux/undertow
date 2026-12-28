"""A world under the orbital gates. Build the map, the tilted sphere
sampler, the rings and their shadow. Nothing here emits animation frames."""
from art import *
import math
from scipy.ndimage import map_coordinates, gaussian_filter
import cv2

P=384
V=176
R=56
# Cosine of the sun's angle where direct light ends, where the whole tile
# may use the night palette, and where the last twilight ends.
DUSK,HANDOVER,DEEP=.14,.085,-.13
STAR=-.32
TILT=.28
SUN=np.array([.78,-.57,.37])
SUN/=np.linalg.norm(SUN)
W,H=336,240
CX,CY=168,104

DAY=colors("000 013 014 025 036 057 066 275 153 264 465 663 765 776 577 777")
# About half of daylight, a little cooler. A night tile then continues a
# shaded day tile without a step. Entry 13 is different. It lights the cities.
NIGHT=colors("000 001 012 012 013 013 023 133 122 132 223 322 323 752 224 334")
GAS=colors("000 001 002 012 113 214 225 236 347 467 677 777 316 535 746 756")
BAND=colors("000 001 112 223 335 457 666 777 776 764 752 733 623 413 214 103")
PAL=np.array([DAY,NIGHT,GAS,BAND],np.int32)
RGB=LEVEL[((PAL[...,None]>>np.array([1,5,9]))&7)]


def clouds(coords,rng,first,layers,contrast):
    shape=coords.shape[1:]
    out=np.zeros(shape)
    grid=rng.standard_normal([48]*len(coords),dtype=np.float32)
    for i in range(layers):
        p=rng.uniform(0,40,size=(len(coords),)+(1,)*len(shape))
        out+=map_coordinates(grid,coords*first*(2**i)+p,order=2,mode="grid-wrap")*contrast**i
    return (out-out.mean())/out.std()


def planet():
    rng=np.random.default_rng(35832)
    y,x=np.mgrid[:V,:P]
    lat=(.5-(y+.5)/V)*np.pi
    phi=x*(2*np.pi/P)
    def globe(angle,latitude=lat):
        return np.array([np.sin(angle)*np.cos(latitude),np.cos(angle)*np.cos(latitude),np.sin(latitude)])
    vec=globe(phi)
    h=clouds(vec,rng,2.1,7,.54)
    height=h-.30
    frost=abs(lat)+.13*h
    base=np.select([height<-.85,height<-.38,height<-.19,height<-.09,height<0],
                   [1,2,3,4,5],default=6)
    soil=np.select([height<.1,height<.26,height<.55,height<1.1,height<1.7],
                   [12,7,9,8,10],default=12)
    sand=clouds(vec,rng,3,4,.65)+np.cos(lat*9)*.35
    soil[(sand>.4)&(height>.2)]=11
    soil[(sand>1.3)&(height>.4)]=12
    soil[(height<.36)&(rng.random(h.shape)>.64)]=13
    base=np.where(height>0,soil,base)
    base[frost>1.23]=14
    base[frost>1.35]=15
    # Turbulence follows broad latitude bands, distorted by a second
    # field and pulled sideways into cyclonic hooks.
    wind=clouds(vec,rng,3,3,.6)
    vapor=clouds(globe(phi+.16*np.sin(8*lat)+wind*.032,lat+wind*.07),rng,7,5,.65)
    base[vapor>.94]=14
    base[vapor>1.37]=15
    print("Map occupancy",np.bincount(base.ravel()))
    return base


def sky():
    rng=np.random.default_rng(22443)
    y,x=np.mgrid[:H,:W]+.5
    x-=CX
    y-=CY
    r=np.hypot(x,y)
    z=np.sqrt(np.clip(R*R-r*r,0,None))
    along=x*np.cos(STAR)+y*np.sin(STAR)
    down=-x*np.sin(STAR)+y*np.cos(STAR)
    vr=down/np.sin(TILT)
    ring=np.hypot(along,vr)
    # A distant star cloud, with dust lanes visible in its light.
    q=clouds(np.array([x,y*1.6]),rng,.019,7,.6)
    dust=clouds(np.array([x,y*1.2]),rng,.029,6,.64)
    line=y+x*.42+8*q+25*np.cos(x/44)
    haze=np.exp(-(line/38)**2)*np.clip(.67+.34*q-.22*dust,0,1.65)
    fog=np.exp(-((y-x*.58+44+13*q)/43)**2)*np.clip(.49+.12*q+.22*dust,0,1.2)
    rgb=np.zeros((H,W,3))+[0,0,30]
    rgb+=np.array([43,22,94])*haze[...,None]+np.array([0,47,63])*fog[...,None]
    rgb+=np.array([98,50,68])*np.maximum(0,(haze-.89)*2)[...,None]
    rgb*=np.clip((135-y)/55,.46,1)[...,None]
    for _ in range(460):
        i,j=rng.integers(1,H-1),rng.integers(1,W-1)
        n=rng.uniform(0,1)**4
        rgb[i,j]+=[21+214*n,29+220*n,40+236*n]
        if n>.89:
            rgb[i-1:i+2,j]+=[50,65,112]
            rgb[i,j-1:j+2]+=[50,65,112]

    # Backlighting from the star just grazing the limb.
    dx=x-46
    dy=y+36
    sun=np.hypot(dx,dy)
    k=(np.exp(-sun/33)*.50+np.exp(-sun/12)*1.45+np.exp(-sun/3)*4)
    k+=np.exp(-abs(dy)*.95-abs(dx)/45)*.7+np.exp(-abs(dx)*1.65-abs(dy)/20)*.4
    rgb+=np.array([245,143,54])*k[...,None]
    rim=np.clip((x*.78-y*.64)/np.maximum(1,r),0,1)
    air=np.exp(-np.maximum(r-R,0)/6)
    rgb+=(np.array([16,62,165])*(air*(.7+rim))[...,None])
    color=np.array([77,164,244])+np.array([195,51,-93])*rim[...,None]
    limb=np.clip(1.7-(r-R+1)*.52,0,1)
    rgb=rgb*(1-limb[...,None])+color*limb[...,None]
    rgb+=np.array([118,124,153])*(np.exp(-((r-R)/.9)**2)*(.3+rim))[...,None]
    rgb+=np.array([255,244,192])*(np.exp(-sun/5)*2)[...,None]

    # A point on the ring plane and the shortest distance between the
    # shadow ray through that point and the planet's centre.
    rz=vr*np.cos(TILT)
    dot=x*SUN[0]+y*SUN[1]+rz*SUN[2]
    dist=np.sqrt(np.maximum(0,ring**2-dot**2))
    lit=np.where(dot<0,np.clip((dist-R+4)/9,.09,1),1)
    lit*=np.where(down<0,.76,1)
    # Radial profile of the separated rails. The thin outer lane ends
    # in a very dark gap while the inner ring is a luminous broad band.
    edge=np.clip(1-(ring-81)/68,0,1)
    metal=np.interp(ring,[78,81,83,86,87,91,92,95,96,98,101,103,109,110,114,118,120,121,124,126,133,134,135,138,140,144,146,147,149],
                         [0,.38,.7,.41,0,0,.26,.38,1,.6,.81,1,.41,.8,.72,.74,.3,0,0,.66,.42,.71,.46,.94,0,0,.95,.24,0])
    metal*=np.clip(.98+.1*np.sin(ring*2.7)+.09*np.cos(ring*7.7+along/3),.52,1.1)
    hole=(r<55.25)
    belt=(metal>.03)&((down>0)|~hole)
    ringcolor=(np.array([111,85,155])+np.array([158,121,32])*edge[...,None])
    ringcolor=ringcolor*(lit*metal*1.32)[...,None]+[11,7,46]
    ringcolor+=np.maximum(0,(metal-.68)*lit)[...,None]*[181,245,325]
    rgb[belt]=ringcolor[belt]
    hole&=~belt
    rgb[hole]=0
    return np.clip(rgb,0,255),hole


def match(rgb,hole):
    samples=tiles(rgb.astype(float))
    invisible=tiles(hole)
    err=((samples[:,None,:,None,:]-RGB[None,:,None,1:,:])*WEIGHT)**2
    cost=err.sum(-1)
    # Earth colours of the night side do not belong in the nebula.
    cost[:,1,:,10:12]=1e9
    bank=(cost.min(-1)*~invisible[:,None,:]).sum(2).argmin(1)
    match=cost[np.arange(len(cost)),bank]
    indices=np.where(invisible,0,1+match.argmin(-1))
    flags=(bank<<13)|0x8000
    name,stream=dedup(indices,flags,W//8,193)
    print("Sky",len(stream)//32,"tiles")
    assert len(stream)<=32*(1280-193)
    return name,stream,untile(RGB[bank[:,None],indices],W)



def sampler(world,hole):
    y,x=np.mgrid[-R:R,-R:R]+.5
    rr=np.hypot(x,y)
    z=np.sqrt(np.clip(R*R-y*y-x*x,0,None))
    along=x*np.cos(STAR)+y*np.sin(STAR)
    down=-x*np.sin(STAR)+y*np.cos(STAR)
    # Spin the surface about the actual normal to the rings.
    lon=np.arctan2(along,z*np.cos(TILT)+down*np.sin(TILT))
    lat=np.arcsin((-down*np.cos(TILT)+z*np.sin(TILT)).clip(-R,R)/R)
    q=np.rint(lon*P/(2*np.pi)).astype(int)
    v=(.5-lat/np.pi)*V
    skyhole=hole[CY-R:CY+R,CX-R:CX+R]
    assert skyhole.shape==(2*R,2*R)
    # The VDP processes a pair of texels per byte. Share latitude
    # across that pair, retain both longitude samples, including the
    # steep chords at the poles. One row can need several spacings.
    buckets={}
    requests=[]
    names=np.zeros((32,64),int)
    dot=(SUN[0]*x+SUN[1]*y+SUN[2]*z)/R
    night=np.zeros((2*R,2*R),bool)
    texel=0
    errors=[]
    for row in range(0,2*R,8):
        for col in range(0,2*R,8):
            area=np.s_[row:row+8,col:col+8]
            if not skyhole[area].any(): continue
            texel+=1
            lit=1 if dot[area][skyhole[area]].max()<HANDOVER else 0
            night[area]=lit
            names[(CY-R+row)//8,(CX-R+col)//8]=texel|(lit<<13)
            for i in range(row,row+8):
                for j in range(col,col+8,2):
                    pair=np.s_[i,j:j+2]
                    active=skyhole[pair]
                    if not active.any():
                        requests.append(None)
                        continue
                    v0=int(v[pair][active].mean().clip(0,V-1))
                    a,b=q[pair]
                    if not active[0]: a=b-1
                    if not active[1]: b=a+1
                    k=(v0,int((b-a+P//2)%P-P//2))
                    buckets.setdefault(k,[]).append(a)
                    requests.append((k,a))
                    errors.extend((v[pair][active]-v0-.5).tolist())
    tex=bytearray()
    cursor={}
    for (row,diff),values in buckets.items():
        low=min(values)
        high=max(values)
        cursor[row,diff]=len(tex)-low
        seq=np.arange(low,high+P)
        tex.extend(((world[row,seq%P]<<4)|world[row,(seq+diff)%P]).astype(np.uint8))
    # Emit a straight-line 68000 scatter/gather specialized to the
    # geometry. Each live longitude change is one pointer addition.
    # A1 is the tile buffer. Six source bases span up to 384 KiB.
    bases=[0,2,3,4,5,6]
    asm=[]
    i=0
    while i<len(requests):
        if requests[i] is None:
            if requests[i:i+4]==[None]*4 and i%2==0:
                asm.append(0x22c0) # move.l d0,(a1)+
                i+=4
            elif requests[i:i+2]==[None]*2 and i%2==0:
                asm.append(0x32c0) # move.w d0,(a1)+
                i+=2
            else:
                asm.append(0x12c0) # move.b d0,(a1)+
                i+=1
            continue
        key,u=requests[i]
        p=cursor[key]+u
        assert p>=0 and p+P<=len(tex)
        asm.extend([0x12e8+bases[p>>16],(p-32768)&65535])
        i+=1
    print(f"Surface {texel} tiles, {len(tex):,} texture bytes in {len(buckets)} rows,"
          f" {len(asm)*2:,} code, latitude RMS {np.std(errors):.3f} texels")
    # The glider's two trails still sample the stars starting at 172.
    assert len(tex)<=393216 and texel<172
    ensure(ASSET/"geography.68k",words(asm))
    ensure(ASSET/"geography.tex",bytes(tex))

    # Intersect the planet's sun rays with the ring plane.
    eta=-down*np.cos(TILT)+z*np.sin(TILT)
    ndotl=(SUN[0]*np.sin(STAR)-SUN[1]*np.cos(STAR))*np.cos(TILT)+SUN[2]*np.sin(TILT)
    lam=-eta/ndotl
    dist=np.sqrt(np.maximum(0,R**2+lam*(lam+2*R*dot)))
    bands=(lam>0)&(((dist>90)&(dist<118))|((dist>125)&(dist<138)))
    highlight=(x/R-SUN[0]*.63)**2+(y/R-SUN[1]*.63)**2
    i,j=(y-.5).astype(int)&3,(x-.5).astype(int)&3
    fine=np.array([[0,2],[3,1]])[i&1,j&1]
    bayer=(np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]])[i,j]-7.5)/16
    # The shadow ink halves whatever is below it. Day to dusk and dusk to
    # night both fade by the pixel, on either side of the palette change.
    day=np.where((dot<DUSK+bayer*.11)|bands,15,np.where(highlight<.002+fine*.002,14,0))
    mask=np.where(night,np.where(dot<DEEP+bayer*.22,15,0),day)
    mask=np.where(skyhole,mask,0)
    grid=tiles(np.pad(mask,8)).reshape(4,4,4,4,64)
    shade=pack(grid.transpose(0,2,3,1,4))
    return words(names),shade,len(requests)


def lettering():
    # Horizon also uses the last width of each letter on its title plane.
    letters=[
        [[(1,1),(1,11),(4,14),(11,14),(14,11),(14,1)]],
        [[(1,14),(1,1),(14,14),(14,1)]],
        [[(1,14),(1,1),(10,1),(14,5),(14,10),(10,14),(1,14)]],
        [[(14,1),(1,1),(1,14),(14,14)],[(2,7),(11,7)]],
        [[(1,14),(1,1),(11,1),(14,4),(14,6),(11,9),(3,9)],[(9,9),(14,14)]],
        [[(1,1),(14,1)],[(7,2),(7,14)]],
        [[(5,1),(10,1),(14,5),(14,10),(10,14),(5,14),(1,10),(1,5),(5,1)]],
        [[(1,1),(1,12),(3,14),(7,8),(8,8),(12,14),(14,12),(14,1)]]]
    out=b""
    for paths in letters:
        p=np.zeros((16,16),np.uint8)
        for pts in paths: cv2.polylines(p,[np.array(pts,np.int32)],False,1,1,cv2.LINE_8)
        color=np.array([8,11,10,9,10,10,11,11,11,10,9,9,9,8,7,7])[:,None]
        for width in range(2,17,2):
            v=np.zeros_like(p)
            p0=np.nonzero(cv2.resize(p.astype(float),(width,16),interpolation=cv2.INTER_AREA)>0)
            v[p0[0],p0[1]+(16-width)//2]=1
            q=np.where(v,color,np.where(np.roll(v,1,axis=0),5,0))
            out+=pack(tiles(q).reshape(2,2,64).transpose(1,0,2))

    # Seven rows of five bits, optical spacing set by the sprite list.
    font={
        'U':[17,17,17,17,17,17,14],
        'n':[0,0,22,25,17,17,17],
        'd':[1,1,13,19,17,17,15],
        'a':[0,0,14,1,15,17,15],
        'C':[14,17,16,16,16,17,14]}
    for c in "UndaC":
        p=np.zeros((8,8),np.uint8)
        for j,k in enumerate(font[c]):
            for x in range(5):
                if k&(16>>x):
                    p[j,x+1]=[7,8,8,8,9,9,10][j]
        out+=pack(p)
    return out


def satellite():
    y,x=np.mgrid[-12:12,-12:12]+.5
    rr=np.hypot(x,y)
    z=np.sqrt(np.clip(11.5**2-rr**2,0,None))
    light=(x*.74-y*.65+z*.10)/11.5
    rock=clouds(np.array([x,y,z]),np.random.default_rng(855),.3,4,.54)
    height=np.rint(3.2+light*5+rock*.88).clip(1,10).astype(int)
    height[(rr>10.2)&(light>.69)]=10
    height[(rr>10.8)&(light>.89)]=11
    height[(rr>10)&(light<.22)]=3
    height[(rr>10.9)&(light<.22)]=4
    height[rr>11.5]=0
    return pack(tiles(height).reshape(3,3,64).transpose(1,0,2))


def scintillation():
    out=b""
    y,x=np.mgrid[-8:8,-8:8]
    d=(x*x+y*y)**.5
    for i in range(8):
        s=i/7
        star=np.where((np.minimum(abs(x),abs(y))==0)&(d<=7*s),9,0)
        star[(d<3*s)&(abs(x)==abs(y))]=8
        star[d<2*s]=10
        star[d<1+s]=11
        if i==0:star[8,8]=9
        out+=pack(tiles(star).reshape(2,2,64).transpose(1,0,2))
    return out


def dusk():
    phases=[]
    for level in range(25):
        rgb=np.rint(((PAL[...,None]>>np.array([1,5,9]))&7)*level/24)
        phases.append(words(rgb.astype(int)@[2,32,512]))
    return b"".join(phases)


def make():
    world=planet()
    image,hole=sky()
    name,stream,background=match(image,hole)
    surface,shade,n=sampler(world,hole)
    assert len(shade)==8192 and len(surface)==4096
    letters=lettering()
    # Pattern 847 starts the live copy of Daybreak's departing sky.
    assert len(letters)==261*32 and len(stream)<=32*(847-193)
    effects=letters+satellite()+scintillation()
    assert len(effects)==302*32
    shader=np.frombuffer(shade,np.uint8)
    dark=(np.where((shader>>4)==14,0,shader&240)|np.where((shader&15)==14,0,shader&15)).astype(np.uint8)
    assert np.all(shader[:3072]==dark[:3072]) and np.all(shader[4096:]==dark[4096:])
    data=words([len(stream),n])+words(PAL)+words(name)+surface+shade+effects+dark[3072:4096].tobytes()+dusk()+stream
    ensure(ASSET/"orbit.bin",data)


if __name__=="__main__":
    make()
