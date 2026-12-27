"""Convert the drowned city, and supply textures for a skinned koi."""
from art import *
from PIL import ImageDraw

def sprite():
    with Image.open(ASSET/"koi.png") as original:
        assert original.mode=="RGBA"
        scale=max((original.width+159)//160,(original.height+79)//80)
        padded=Image.new("RGBA",(scale*160,scale*80))
        padded.paste(original,((padded.width-original.width)//2,(padded.height-original.height)//2))
        logical=padded.resize((160,80),Image.Resampling.NEAREST)
        logical.save(ASSET/"koi160.png")
        return np.asarray(logical)


def fish():
    raw=sprite()
    active=raw[...,3]>127
    p=quant(raw[...,:3])
    codes=choose(np.bincount(p[active],minlength=512),13,required=(1,511))
    dst=1+DIST[np.ix_(p.flatten(),codes)].argmin(1).reshape(p.shape)
    idx=np.where(active,dst,0)
    tex=np.zeros((82,128),np.uint8)
    tex[:80]=np.frombuffer(pack(np.pad(idx,((24,24),(0,0))).reshape(128,80,2)
                                   .transpose(1,0,2)),np.uint8).reshape((80,128))
    verify_poses(active)
    pal=np.r_[0,WORD[codes],0,0]
    for x in range(0,164,2):
        ys=np.where(active[:,x:x+2])[0]
        low,high=(ys.min(),ys.max()+1) if len(ys) else (128,0)
        tex[x//2,:4]=np.frombuffer(words([low,(high-low)&65535]),np.uint8)
    return pal,tex.tobytes()


def verify_poses(active):
    # The joint cycle is exactly 256 ticks. Recreate every position in
    # integer arithmetic. Bound ALL source and destination accesses,
    # including transparent padding copied at the end of each panel.
    mask=active.reshape(80,80,2).any(2)
    x=np.arange(80)
    low=np.r_[np.where(mask,x[:,None],128).min(0),128,128]
    high=np.r_[np.where(mask,x[:,None]+1,0).max(0),0,0]
    wave=lambda i:np.rint(256*np.sin(2*np.pi/256*i)).astype(int)
    t=np.arange(256)[:,None]
    p=x&~3
    a=np.clip(((wave(4*(t-p)) * (2+(p>>3)+(p>>5)))>>8)+(wave(t+64)>>6)+(wave(t*5)>>7),-20,20)
    adv=65536//wave(a+64)
    rise=(wave(a)*adv)>>7
    first=lambda q:np.c_[np.zeros(256,dtype=int),q[:,:79]].cumsum(1)
    u=((first(adv)+128)>>8).reshape(256,10,8)
    y=(first(rise)>>8).reshape(256,10,8)
    top=(low[u]+y).min(2)
    bottom=(high[u]+y).max(2)
    rows=((bottom-top)+7)&~7
    first_byte=24+top[:,:,None]-y
    end_byte=first_byte+rows[:,:,None]
    assert 4<=first_byte.min() and end_byte.max()<=128
    assert u.max()<82 and rows.min()>0 and rows.max()<=64
    assert rows.sum(1).max()<=504 and ((rows+31)//32).sum(1).max()<=20
    print(f"Koi checked 256 poses, source rows {first_byte.min()}..{end_byte.max()-1}, peak {rows.sum(1).max()*8} bytes")


def foreground():
    # Dark sea fans are a separate layer. The hardware scroll bends
    # the whole canopy independently of the masonry behind it.
    rng=np.random.default_rng(4137)
    plate=Image.new("L",(512,224))
    ink=ImageDraw.Draw(plate)
    def branch(x,y,angle,length,thick,depth):
        slope=rng.uniform(-.45,.45)
        curve=[(x,y)]
        for i in range(3):
            angle+=slope/3+rng.uniform(-.14,.14)
            x+=length*np.sin(angle)/3
            y-=length*np.cos(angle)/3
            curve.append((round(x),round(y)))
        ink.line(curve,fill=2,width=thick+1)
        if depth==0:
            ink.line(curve,fill=int(rng.choice([5,11,14])),width=1)
            if rng.random()<.54:
                ink.point(curve[-1],fill=int(rng.choice([3,8])))
        else:
            ink.line(curve,fill=5 if depth<3 else 2,width=thick)
            for s in (-1,1):
                branch(x,y,.76*angle+s*rng.uniform(.25,.7),length*rng.uniform(.68,.87),max(1,thick-1),depth-1)
    for x,angle,size in ((32,-.53,10),(84,.2,16),(62,-.43,18),(110,.74,13),(119,.2,10)):
        branch(x,232,angle,size,6,5)
    land=[(0,224)]+[(x,round(227-18*np.exp(-((x-76)/35)**2)+rng.uniform(-4,4))) for x in range(12,154,2)]+[(176,224)]
    ink.polygon(land,fill=2)
    ink.line(land,fill=11)
    pixels=np.roll(np.array(plate),-56,axis=1)
    assert not np.any(pixels[:160])
    maps,stream=dedup(tiles(pixels),np.full(64*28,0xc000),64,0xd000//32)
    print("Sea fan",len(stream)//32,"tiles")
    assert len(stream)<=4096
    return words(maps)+stream.ljust(4096,b"\0")


def shimmer():
    pi2=np.pi*2
    t=np.arange(64)[:,None]
    y=np.arange(32)
    wave=np.rint((1-y/32)**1.4*(
          2.45*np.cos(t*(pi2/64)+y*.59)+1.4*np.sin(y*1.93-t*pi2/32)
          +2.6*np.cos(y*.18+t*pi2/32)))
    return words(np.clip(wave,-5,5).astype(int)&0xffff)


def minnow():
    body=["0000000000000000","0000000000900000","0000013399900000",
          "000033dd94493300","0000013d39323000","0000000033000000",
          "0000000003000000","0000000000000000"]
    result=b""
    for phase in range(4):
        pat=np.array([[int(n,16) for n in row] for row in body])
        h=[1,2,3,2][phase]
        pat[3,3:6]=3
        pat[4,3:6]=9
        for sign in (-1,1):
            for i in range(h+1):
                pat[3+(sign<0)-sign*i,3-i:5-i]=3 if sign<0 else 9
        result+=pack(tiles(pat))
    return result


def pupil():
    # The highlight and shadow instructions here are sprite colours
    # E and F. The opaque centre fits the statue's original eyelids.
    atlas=[]
    y,x=np.mgrid[-12:12,-12:12]
    for phase in range(8):
        d=(x*x+y*y)**.5
        a=np.arctan2(y,x)
        spines=np.maximum(np.abs(np.cos(a*2)),np.abs(np.cos(a*4))*.8)**14
        r=phase/8*(5+spines*7)
        z=np.select([d<r*.26,d<r*.44,d<r*.55,d<r*.85,d<r],
                    [2,7,10,14,14],default=0)
        z[(y==0)&(abs(x)<phase*1.6)]=7
        z[(x==0)&(abs(y)<phase*1.5)]=7
        z[d<r*.4]=2
        if phase<=3:
            z[:]=0
            c=min(phase+2,4)
            z[12-c//2:13,10:21]=1
            z[12-c//2:13,10:13]=0
            z[12-c//2:13,12:13+c]=9
            z[12-c//2:13,15:18]=8
            z[12-c//2:13,13:15]=6
            z[11,14]=2
            z[12,14]=4
            z[13,10:14]=1
            z[12,11]=1
            z[11,17:21]=1
            if phase==0: z[10:12,10:19]=0
        atlas.append(pack(tiles(z).reshape(3,3,64).transpose(1,0,2)))
    return b"".join(atlas)


def eclipse():
    # A row spans a chord of the aperture. Its two reflected rims share
    # patterns, so the 512 x 256 surface takes only a few tiles.
    w,x=np.mgrid[:256,:512]
    a=np.abs(x*2-511)//2
    d=w-a-1
    glow=np.select([d<0,d==0,d==1,d<4,d==4,d<8,d<9,d<14,
                    d<17,d==17,d<28,d<31,d==31,d<46,d==46],
                    [0,14,2,7,8,10,3,6,13,9,12,11,13,4,11],default=1)
    # Fine rays fracture as the edge advances.
    for i in [3,5,12,18,30,39,50,54]:
        glow[(d==i)&((w//3+i)%5==0)]=2+i%8
    glow[(d>3)&(d<39)&(((w//4+a//2)%12)==0)]=5
    maps,gfx=dedup(tiles(glow),np.full(64*32,0xe000),64,1234)
    print("Aperture",len(gfx)//32,"tiles")
    assert len(gfx)<=200*32
    return words(maps)+gfx.ljust(6400,b"\0")


def masonry(koi):
    scene=source("temple",512,224)
    pal,idx,flags=fit(scene,banks=3,dither=6,starts=5)
    pal[3]=koi
    # Pattern slots are recycled only once the old column has departed.
    x,y=np.meshgrid(np.arange(64),np.arange(28))
    slots=(x%44)*28+y+1
    names=np.zeros((32,64),np.uint16)
    names[:28]=slots|flags.reshape(28,64)|0x8000
    gfx=pack(idx.reshape(28,64,64).swapaxes(0,1))
    return words(pal)+words(names)+gfx


if __name__=="__main__":
    pal,tex=fish()
    ensure(ASSET/"sanctum.bin",masonry(pal)+tex+foreground()+shimmer()+minnow()+pupil()+eclipse())
