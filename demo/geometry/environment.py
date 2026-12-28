"""The drowned city. Paint one set of indexed 8x8 cells for the VDP.

The camera and the refractive motion are in manta.c. These are source
textures, so the cost is independent of the duration of a flight.
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


WATER = [
    "000","001","002","012","013","023","024","034",
    "035","045","056","066","167","277","477","777"
]
METAL = [
    "000","001","002","012","013","023","034","045",
    "056","167","477","313","513","723","743","765"
]
BEACONS = [
    "000","001","113","035","057","077","377","777",
    "212","413","713","734","754","775","466","246"
]
CARAPACE=[
    "001","001","112","124","235","356","567","777",
    "213","513","722","743","776","077","157","035"
]
PALETTES = [WATER, METAL, BEACONS]


def colors(pal):
    return np.array([[int(v) for v in x] for x in pal], dtype=np.float32)


def md(pal):
    return [(int(b)<<9)|(int(g)<<5)|(int(r)<<1) for r,g,b in pal]


def sky():
    y,x = np.mgrid[0:256,0:512]
    d = (x-258)/(y+95)
    shafts = 1.0*np.sin(d*9.3)+0.45*np.cos(18*d+2) + 0.32*np.sin(d*36)
    shafts += 0.3*np.cos(d*46.5)+0.25*np.sin(d*23.4)
    shafts += 0.22*np.sin(d*90+1.9)+0.13*np.cos(d*134)
    beams = np.exp(-((x-258)/(160+y*.2))**2)
    level = 5.2 + 2.8*beams + 3.2*np.exp(-y/55)
    level += beams * (shafts+0.3)*np.clip(1.7-y/116,0,1.3)
    level -= np.clip((y-86)/90, 0, 1)
    level += 2.2*beams*np.exp(-((y-164)/45)**2)
    # The foreshortened light pattern breaks up at the water's underside.
    u=(x-258)*.073*(1+y*.02)
    v=24*np.log(y+8)
    l=np.sin(u+v)+np.cos(u*.81-v*.41)+np.sin(u*1.1-v*2.7+np.cos(u))
    l+=np.cos(u*.14+v*1.8)*.7+np.cos(u*2.3-v)*.4
    wave=np.clip(1-abs(l)*1.1,0,1)
    level += (2.7*wave+1.2*np.sin(l)+1.4)*np.clip(1-y/45,0,1)
    level[:,:256]=level[:,511:255:-1]
    return np.clip(np.round(level),1,15).astype(np.uint8)


def city():
    rng=random.Random(1073)
    rand=rng.randint
    im=Image.fromarray(sky())
    d=ImageDraw.Draw(im)
    def rect(l,t,r,b,c):
        if l<=r and t<=b:
            d.rectangle((l,t,r,b),fill=c)
    def path(points,c):
        d.line(points,fill=c)
    def point(x,y,c):
        d.point((x,y),fill=c)
    def wire(x1,y1,x2,y2,slack,c):
        path([(x1+k, round(y1+(y2-y1)*k/(x2-x1)
                        +slack*math.sin(math.pi*k/(x2-x1)))) for k in range(x2-x1+1)],c)

    floor=200
    # The near-black and electric-coral inks occupy slots 16..31 here.
    # The encoder assigns the whole cell to the appropriate palette line.
    def building(l,w,top,layer,shape):
        r=l+w-1
        mid=(l+r)//2
        lit=l<260
        dark=[6,4,3,1][layer]
        cool=[7,5,4,2][layer]
        edge=[8,6,6,4][layer]
        glow=[9,8,7,9][layer]
        sep=max(2,w//4)
        red=layer>0 and rand(0,6)<=layer
        led=30 if red else 11
        if shape==0:
            rect(mid-1,top-w,mid,top,dark)
            rect(l+sep,top-5,r-sep,top,cool)
            rect(l+2,top-3,r-2,top,dark)
            point(mid,top-w,led)
        elif shape==1:
            for dx in (-sep,sep):
                rect(mid+dx-1,top-w//2,mid+dx+1,top,dark)
                point(mid+dx,top-w//2,led)
            rect(l+3,top-6,r-3,top,cool)
        elif shape==2:
            d.polygon([(l,top),(r,top-w//2),(r,top)],fill=dark)
            path([(l,top),(r,top-w//2)],edge)
        elif shape==3:
            d.ellipse((l+1,top-w//2,r-1,top+w//2),fill=dark)
            rect(mid,top-w//2-4,mid,top,cool)
        rect(l,top,r,floor,dark)
        if w>5:
            rect(l+1,top+1,l+sep, floor,cool)
            rect(r-1 if lit else l,top,r if lit else l,floor,edge)
        if layer==0:
            for j in range(top+3,floor,4):
                if rand(0,4)==0: point(l+3,j,glow)
            return
        bands=rand(1,4)
        for j in range(top+3,floor,4):
            if bands==1:
                rect(l+2,j,r-2,j,cool)
            elif j%12<=3:
                rect(l,j,r,j,cool)
            if rand(0,4)<2:
                for k in range(l+2,r-1,4):
                    if rand(0,6)<2:
                        rect(k,j,k+1,j,led if rand(0,9)<3 else glow)
        if layer<2: return
        rect(l,top+2,r,top+3,dark)
        rect(l,top+1,r,top+1,edge)
        if red:
            rect(l+2,top+5,l+2,top+11,28)
        if w>=13:
            for j in range(top+4,floor,15):
                rect(mid+1,j,mid+3,j+7,cool)
                if rand(0,2)==0:
                    rect(mid+2,j,mid+2,j+4,led)

    # Scale the distant towers down toward the centre of the passage.
    for layer in (0,1,2):
        x=-12
        while x<512:
            w=rand(3+layer*4,9+layer*6)
            depth=abs(x-255)/256
            h=rand(12,40)+round((28+layer*16)*depth**1.4)
            h+=round((9+7*layer)*math.sin(x*.038+layer))
            top=max(45,floor-h-(2-layer)*11)
            building(x,w,top,layer,rand(0,4))
            x+=w+rand(-2,3+layer*6)
    for x,w,y in [(14,36,53),(70,20,85),(99,15,112),(129,21,130),
                  (352,27,121),(403,16,92),(447,26,71),(481,20,63)]:
        building(x,w,y,3,rand(0,4))

    def needle(x,top,w):
        rect(x-1,top,x,top+30,2)
        rect(x-1,top+2,x+1,top+4,3)
        rect(x-3,top+12,x+3,top+26,1)
        rect(x-2,top+14,x,top+19,4)
        rect(x-1,top+15,x-1,top+17,30)
        rect(x-6,top+22,x+6,top+29,3)
        rect(x-7,top+23,x+7,top+24,1)
        rect(x-w+2,top+27,x+w-2,floor,2)
        rect(x-w+3,top+28,x+w-4,floor,1)
        rect(x-w,top+36,x+w,floor,1)
        rect(x+1,top+27,x+w-2,floor,3)
        rect(x+3,top+29,x+w-2,floor,2)
        for h in range(top+42,floor-8,20):
            rect(x-w,h,x+w,h+1,3)
            rect(x-w+2,h+2,x-w+4,h+8,2)
            rect(x-w+3,h+3,x-w+3,h+6,6)
            if rand(0,1):
                rect(x+3,h+5,x+5,h+5,28)
                point(x+4,h+5,30)
        rect(x-1,top+31,x-1,top+48,5)
        rect(x-2,top+35,x-2,top+44,9)
        rect(x-3,top+36,x-3,top+41,13)
        point(x,top,31)
        point(x,top-1,29)
        point(x-1,top,29)
    wire(41,58,136,100,30,3)
    wire(41,61,136,102,31,4)
    wire(379,101,450,69,26,3)
    wire(379,99,450,65,21,3)
    needle(136,77,11)
    needle(379,59,13)
    needle(48,11,14)
    needle(461,13,16)
    # A lit transit line runs along the edge of the drowned quays. Its
    # upper lamps and lower conduit reflect into the faster scroll below.
    for div in range(0,512,32):
        y=rand(183,189)
        rect(div,y,div+31,199,1)
        rect(div,y+1,div+31,y+1,5)
        rect(div+2,y+2,div+30,y+2,2)
        rect(div+3,191,div+20,191,3)
        if y<187:
            for k in range(0,32,8):
                rect(div+k+1,y+3,div+k+4,y+3,rand(4,8))
                if rand(0,2)==0: rect(div+k+2,y,div+k+3,y,30)
        rect(div,193,div+31,193,4)
        rect(div,194,div+31,194,2)
        rect(div+1,195,div+2,199,4)
        rect(div+30,195,div+31,199,2)
        for i in range(4):
            x=div+6+6*i
            rect(x,196,x+3,196,6)
            rect(x,197,x+2,197,3)
            rect(x,198,x+5,198,2)
        if div%64==0:
            rect(div+2,187,div+10,199,1)
            rect(div+3,188,div+9,188,6)
            rect(div+5,189,div+7,189,30)
            rect(div+6,190,div+6,194,28)
            rect(div+4,195,div+8,196,4)
            rect(div+3,198,div+9,198,5)
        else:
            rect(div+10,192,div+27,192,8)
            rect(div+15,192,div+23,192,12)
            rect(div+18,192,div+20,192,14)
            rect(div+1,193,div+6,193,28)
            rect(div+2,193,div+4,193,30)
    data=np.array(im)
    for y in range(floor,256):
        data[y]=data[2*floor-1-y]
    return data


def encode(im):
    # Keep a bright lamp intact even where it crosses a shaft of water.
    metal=np.argmin(((colors(WATER)[:,None]-colors(METAL)[None,:11])**2).sum(-1),axis=1)
    cells=im.reshape(32,8,64,8).transpose(0,2,1,3).reshape(-1,8,8).copy()
    pal=(cells.max(axis=(1,2))>15).astype(int)
    remap=np.r_[metal,np.arange(16)].astype(np.uint8)
    cells[pal>0]=remap[cells[pal>0]]
    return cells, pal


def preview(cells,pal,palettes=PALETTES):
    rgb=np.stack([colors(p) for p in palettes])
    image=rgb[pal[:,None,None],cells].reshape(32,64,8,8,3).transpose(0,2,1,3,4)
    return Image.fromarray((image.reshape(256,512,3)*(255/7)).astype(np.uint8))


def pack(cells,pal,limit,palettes=PALETTES):
    """Keep hard edges, lights and common tiles first. Fill the rest of the
    map with nearest matching cells including both hardware mirror bits."""
    catalog={}
    source=[]
    weights=[]
    refs=[]
    for i,c in enumerate(cells):
        x,y=i%64,i//64
        key=(int(pal[i]),c.tobytes())
        w=(18 if y<18 else 9 if y<25 else 2) * (4 if 9<=x<55 else 2)
        if y<16 and c.max()-c.min()<=2 and c.min()>=5:
            w*=4
        if key not in catalog:
            catalog[key]=len(source)
            source.append(i)
            weights.append(w)
        else:
            weights[catalog[key]]+=w//4
        refs.append(catalog[key])
    ids=np.array(source)
    colors3=np.stack([colors(p) for p in palettes])
    rgb=colors3[pal[ids,None,None],cells[ids]]
    base=rgb.reshape(len(ids),-1)
    lens=(base*base).sum(axis=1)
    penalty=lens[:,None]+lens[None,:]
    best=np.full_like(penalty,1e9)
    flips=np.zeros_like(penalty,dtype=np.uint16)
    for f in range(4):
        a=rgb[:,::-1 if f&2 else 1,::-1 if f&1 else 1,:].reshape(len(ids),-1)
        dist=penalty-2*(base@a.T)
        flips[dist<best]=f
        np.minimum(best,dist,out=best)
    best[pal[ids,None]!=pal[None,ids]]=1e9
    w=np.array(weights)
    cost=np.full(len(ids),2e9)
    which=np.zeros(len(ids),dtype=int)
    chosen=[]
    for j in range(limit):
        k=int(np.argmax(cost*w))
        if cost[k]==0: break
        chosen.append(k)
        near=best[:,k]
        which[near<cost]=j
        np.minimum(near,cost,out=cost)
    chosen=np.array(chosen)
    bitmap=cells[ids[chosen]]
    rot=flips[np.arange(len(ids)),chosen[which]]
    return bitmap,which[refs],rot[refs]


def unpack(bitmap,refs,rot):
    cells=bitmap[refs].copy()
    for f in range(4):
        m=rot==f
        cells[m]=cells[m,::-1 if f&2 else 1,::-1 if f&1 else 1]
    return cells


def pattern_bytes(bitmap):
    a=bitmap[:, :, ::2]<<4
    a|=bitmap[:, :, 1::2]
    return a.tobytes()


def words(values):
    return np.asarray(values).astype(">u2").tobytes()


def texture(im,slots):
    cells,pal=encode(im)
    bitmap,refs,rot=pack(cells,pal,len(slots))
    gen=np.asarray(slots)[refs] | (rot.astype(int)<<11) | ((pal+1)<<13)
    stream=pattern_bytes(bitmap).ljust(len(slots)*32,b"\x00")
    return stream + words(gen)


def sprite_sheet(out,write):
    a=bytearray()
    b=bytearray()
    labels=[]
    offsets={}
    def sprite(name,im,bank=0):
        data=b if bank else a
        tile=(1984 if bank else 1664)+len(data)//32
        if name:
            labels.append(f"#define LAMP_{name} {tile}")
            offsets[name]=tile
        w,h=im.size
        assert w%8==h%8==0
        src=np.array(im).reshape(h//8,8,w//8,8).transpose(2,0,1,3)
        data.extend(pattern_bytes(src.reshape(-1,8,8)))

    def icon(name,rows,bank=0):
        im=Image.fromarray(np.array([[int(q,16) for q in row] for row in rows],dtype=np.uint8))
        sprite(name,im,bank)

    # Vertical and horizontal sprite flips cover the other three quadrants.
    for size in (8,16):
        for i in range(9):
            angle=i*math.pi/16
            y,x=np.mgrid[0:size,0:size]-(size-1)/2
            u=x*math.cos(angle)+y*math.sin(angle)
            v=y*math.cos(angle)-x*math.sin(angle)
            r=abs(v)
            k=size*.42
            col=np.where((r<1.6)&(abs(u)<k+1),1,0)
            col[(r<.84)&(abs(u)<k)]=3
            col[(r<.78)&(abs(u)<1.9)]=5
            col[(r<.78)&(abs(u)<.66)]=7
            sprite(f"LINK{size}" if i==0 else None,Image.fromarray(col.astype(np.uint8)))
    lut=[]
    for y in range(32):
        for x in range(32):
            ang=round(math.atan2(y,x)*16/math.pi)
            lut.append((ang*4+9+128) if x*x+y*y>=53 else ang)
    labels+=["static const u8 link_angle[1024] = {"]
    for i in range(0,len(lut),32):
        labels+=["    "+",".join(map(str,lut[i:i+32]))+","]
    labels+=["};"]

    icon("EYE",[
        "00000000","00111100","01255210","01577510",
        "01255210","00111100","00000000","00000000"])
    icon("BEACON",[
        "00000000","00009000","000ab000","009d7a90",
        "009bda00","00009000","00000000","00000000"])
    icon("ICE",[
        "00000000","00000000","00004000","00057400",
        "00045000","00000000","00000000","00000000"])
    icon("TIP",[
        "00000000","00009000","009aba00","0ab77ba0",
        "009bba00","0000a000","00000000","00000000"])
    icon("FLARE",[
        "000000000003000000000000",
        "000000000004000000000000",
        "000000000045400000000000",
        "033334445567765544443330",
        "000000000457540000000000",
        "000000000004000000000000",
        "000000000003000000000000",
        "000000000000000000000000"])
    icon("SUN",[
        "000000000009000000000000",
        "00000000000a000000000000",
        "0000000000aba00000000000",
        "099999aabbc77cbbbaaa9990",
        "000000000ac7ca0000000000",
        "00000000000b000000000000",
        "000000000009000000000000",
        "000000000000000000000000"])
    icon("PORT",[
        "00000000","00011000","001aa100","01b77b10",
        "001cc100","00011000","00000000","00000000"])
    icon("LENS",[
        "00000000","00000000","00012000","00175100",
        "00051000","00000000","00000000","00000000"])
    # Faint dust, motes and small bubbles. The rasterizer assigns size
    # according to each particle's current perspective scale.
    for strength in range(8):
        im=Image.new("L",(8,8))
        d=ImageDraw.Draw(im)
        if strength<3:
            d.point((4,4),fill=(3,14,6)[strength])
        elif strength<5:
            d.point((4,4),fill=7)
            d.point((3,4),fill=14)
            d.point((4,3),fill=3)
        else:
            k=strength-4
            d.arc((4-k,4-k,4+k,4+k),100,247,fill=3)
            d.arc((4-k,4-k,4+k,4+k),-40,72,fill=14)
            d.point((4-k,3),fill=7)
            d.point((4+k,5),fill=6)
        sprite("MOTE" if strength==0 else None,im)
    # Near-field glints cross the eye line in the fast passage.
    for i in range(9):
        a0=i*math.pi/16
        im=Image.new("L",(16,16))
        d=ImageDraw.Draw(im)
        for k in range(-7,8):
            px=round(7.5+k*math.cos(a0))
            py=round(7.5+k*math.sin(a0))
            d.point((px,py),fill=3 if k<-3 else 14 if k<5 else 7)
        sprite("STREAK" if i==0 else None,im)

    for i,angle in enumerate([2,0,-1,0]):
        im=Image.new("L",(8,8))
        d=ImageDraw.Draw(im)
        d.line([(0,3-angle),(2,3),(3,4),(5,3),(7,3-angle)],fill=2)
        d.point((4,4),fill=1)
        sprite("GULL" if i==0 else None,im)
    for i in range(4):
        im=Image.new("L",(16,8))
        d=ImageDraw.Draw(im)
        r=2*i
        d.line([(7-r,4),(8+r,4)],fill=6+i%2)
        d.line([(7-i,4),(8+i,4)],fill=12 if i<2 else 7)
        if i==3:
            d.line([(2,5),(8,5)],fill=5)
        sprite("GLINT" if i==0 else None,im)

    # A single seamless crest of foam. At the surface the map advances
    # under these two rows, independent of both parallax scroll tables.
    y,x=np.mgrid[0:16,0:256]
    phase=x*math.tau/256
    rng=np.random.default_rng(42)
    z=y+2.5*np.sin(phase*3)+1.4*np.sin(phase*11)+.9*np.sin(phase*15)+.34*rng.normal(size=x.shape)
    spray=np.select([z<1,z<3,z<5,z<7,z<9,z<11,z<13],[6,14,7,6,14,5,4],3)
    spray[0]=7
    spray[(rng.random(x.shape)<.22)&(z<12)]=7
    spray[(rng.random(x.shape)<.08)&(z>11)]=14
    b.extend(pattern_bytes(spray.astype(np.uint8).reshape(2,8,32,8).transpose(0,2,1,3).reshape(-1,8,8)))
    foam=np.arange(64).reshape(2,32)+1984
    write(out/"ray_foam.bin",words(np.tile(foam,(1,2))|0xe000))
    surge=[]
    for k in range(-52,28):
        amp=math.exp(-(k/14)**2) if k>=-28 else 0
        v=math.sin(.53*k)+.47*math.sin(1.7*k)
        surge.extend([round(3*amp*v),round(-9*amp*v)])
    write(out/"ray_surge.bin",words(surge))

    assert len(a)<=4096 and len(b)<=2048
    write(out/"ray_sprites.bin",bytes(a).ljust(4096,b"\x00")+bytes(b).ljust(2048,b"\x00"))
    write(out/"lamps.h","\n".join(labels)+"\n")
    return offsets


# First tile, first pattern in ray_city.bin and how many.
CITY_SLOTS=((609,0,671),(1396,671,8),(1408,679,128),(1652,807,8),(1940,815,12),(1980,827,4))


def emit(out,write):
    # Each foreground map is 28 rows. The columns of the hull can slide a
    # few lines up or down, so the next row and the last one stay empty.
    # The two between them are never fetched. Use those cells too, and the
    # gaps behind the sprite and line tables. D000 and F800 are for sprite art.
    slots=[tile for first,_,n in CITY_SLOTS for tile in range(first,first+n)]
    write(out/"ray_city.bin",texture(city(),slots))
    t=np.arange(512)
    wave1=np.round(np.sin(t*math.tau/64)+0.4*np.sin(t*math.tau/32))
    # One sample per tick, with distinct swells at the surface and on
    # the floor. Keep the 256-sample period for the seamless city entry.
    theta=t*math.tau/256
    wave2=np.rint(2.5*np.sin(4*theta)+.75*np.sin(9*theta+.6))
    wave3=np.rint(3.2*np.sin(3*theta-.4)+1.1*np.sin(7*theta)+.45*np.cos(11*theta))
    # Positive halfwords allow each longword add to combine two lines
    # without a carry crossing into its neighbour.
    swell=2.3*np.sin(t*math.tau*19/256)+1.9*np.sin(t*math.tau*87/256)+.9*np.cos(t*math.tau*123/256)
    data=words(wave1+16)+words(wave2+16)+words(wave3+16)
    for scale in (.55,1.05,1.9):
        data+=words(np.rint(scale*swell)+16)
    write(out/"ray_water.bin",data)
    lamps=sprite_sheet(out,write)
    coatings(out,write)
    grades(out,write)
    specks(out,write,lamps)
    return lamps


def specks(out,write,lamps):
    rng=random.Random(541)
    words0=[]
    for i in range(24):
        a=(i+rng.random())*math.tau/24
        x,y=212*math.cos(a),154*math.sin(a)
        angle=round(math.atan2(abs(y),abs(x))*16/math.pi)
        tile=lamps["STREAK"]+4*angle
        if x<0: tile|=0x0800
        if y<0: tile|=0x1000
        words0.extend([rng.randrange(256)*2, round(y*2), round(x*2),
                       21+i if i<23 else 0,tile|0xe000])
    radius=[round(32760*(.167+.833*(t/255)**2.4)) for t in range(256)]
    sprites=[(lamps["MOTE"]+t//32)|(0x6000 if t<194 else 0xe000) for t in range(256)]
    write(out/"ray_specks.bin",words(words0+radius+sprites))


def grades(out,write):
    dusk = [
        "000","001","102","112","113","213","214","224",
        "325","426","536","646","656","766","776","777"
    ]
    steel = [
        "000","001","102","112","113","114","224","325",
        "426","547","767","034","046","057","077","477"
    ]
    deep = [
        "000","001","001","002","002","012","013","014",
        "024","025","035","036","047","157","267","577"
    ]
    submarine = [
        "000","001","001","002","012","013","024","035",
        "046","056","267","302","413","523","734","766"
    ]
    p0=colors(CARAPACE+WATER+METAL+BEACONS)
    p1=colors(CARAPACE+dusk+steel+BEACONS)
    p2=colors(CARAPACE+deep+submarine+BEACONS)
    p1[3:7]=colors(["224","345","456","667"])
    p2[3:7]=colors(["124","235","356","467"])
    palette=[]
    for s in range(17):
        for beat in range(4):
            c=np.rint((p0*(8-s)+p1*s)/8 if s<=8 else (p1*(16-s)+p2*(s-8))/8)
            if beat>=1:
                c[[9,44,46,57],1]+=1
            if beat>=2:
                c[[6,10,26,28,30,40,41,43,45,58],1]+=1
                c[[29,30,61],0]+=1
            if beat>=3:
                c[[9,10,11,45,46,58,59],2]+=1
                c[[5,12,23,24,25,26,27],2]+=1
            palette+=md(np.clip(c,0,7))
    write(out/"ray_grades.bin",words(palette))
    # One row of the ship's palette can respond to the live instrument
    # while the other three rows keep the score and scene lighting.
    # Bend from hot rose through yellow gold into sea glass.
    metal=[
        "001 102 213 413 715 746 766 777 013 035 057 077 577 077 157 035",
        "001 101 212 412 722 743 765 777 013 025 157 477 777 077 157 035",
        "001 102 213 423 642 763 776 777 013 035 067 377 777 077 157 035",
        "001 102 214 335 467 677 776 777 213 413 724 754 777 077 157 035",
        "001 012 024 036 067 277 577 777 212 512 734 765 777 077 157 035",
    ]
    base=colors(CARAPACE)
    grades=[colors(s.split()) for s in metal]
    lamps=[]
    for level in range(1,5):
        for key in range(17):
            low=min(3,key//4)
            high=key-low*4
            bright=(grades[low]*(4-high)+grades[low+1]*high)/4
            lamps+=md(np.rint(((4-level)*base+level*bright)/4))
    write(out/"ray_chord.bin",words(lamps))


def coatings(out,write):
    # A strip of the environment through each of the hull materials.
    # The reflected horizon and its thin specular seam sweep across the
    # facets as the camera and the two wing joints turn independently.
    mats=[
        (1,1,1,1,1,1),(1,1,1,1,2,2),(1,2,2,3,4,5),
        (2,2,3,3,4,14),(2,3,4,5,6,7),(3,4,5,6,6,7),
        (4,5,6,6,7,7),(5,6,7,7,7,7),(8,8,9,10,11,12),
        (8,9,10,10,11,12),(9,9,10,11,12,12)
    ]
    ramp=[]
    for k,m in enumerate(mats):
        for i in range(512):
            f=(i+k*31)%256
            z=2.15+.73*math.sin(math.tau*f/128)+.46*math.sin(math.tau*f/47)
            if 49<=f<61: z=3+(f-49)/6
            if 61<=f<64: z=5
            if 64<=f<69: z=0
            if 69<=f<84: z=1
            if 157<=f<160: z=4
            if 163<=f<178: z=3
            if 208<=f<210: z=4
            v=m[round(z)]
            ramp.extend([17*v]*4)
    write(out/"ray_shade.bin",bytes(ramp))


if __name__=="__main__":
    import sys
    out=Path(sys.argv[1])
    cells,pal=encode(city())
    print("cells",len(set(q.tobytes() for q in cells)))
    p=preview(cells,pal)
    p.resize((1024,512),0).save(out/"city.png")
    bitmap,refs,rot=pack(cells,pal,820)
    crop=preview(unpack(bitmap,refs,rot),pal)
    test=np.array(crop)
    for y in range(200,256):
        test[y]=np.roll(test[y],round(3*math.sin(y*.6)+2*math.cos(y*4.8)),axis=0)
    Image.fromarray(test).resize((1024,512),0).save(out/"city-small.png")
