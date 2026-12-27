"""Schedule pattern replacement behind the closing iris. No transition frames."""
import argparse
import json
from pathlib import Path
import re
import struct
import sys

sys.path.append(str(Path(__file__).resolve().parents[1]/"tools"))
from art import ASSET, colors, dedup, ensure, pack, tiles, words, np

# Every PAL field has a corresponding NTSC tick. An extra NTSC tick
# advances the geometry but doesn't need another pattern transfer.
CLOCK = (364,366,367,368,369,370,372,373,374,375,376,378,379,380,381,382)
RADIUS = (222,203,184,164,137,112,89,70,52,29)


def schedule(out):
    data=(out/"fracture.bin").read_bytes()
    pos=int(re.search(r"fr_face,fr_assets\+(\d+)",(out/"fracture.inc").read_text()).group(1))
    faces=np.frombuffer(data,">u2",offset=pos,count=2048).reshape(32,64)&2047
    assert (faces>=105).all() and (faces<=980).all()
    # Find the point closest to the pupil for *every* use of a tile.
    # Four spare pixels per side allow for integer rounding and scroll.
    y,x=np.mgrid[:256,:512]
    x=np.abs(x-159.5)
    y=np.abs(y-111.5)
    u=np.maximum(np.minimum(x,512-x)-4,0)
    v=np.maximum(np.minimum(y,256-y)-4,0)
    distance=np.full(1536,9999.)
    np.minimum.at(distance,np.repeat(np.repeat(faces,8,axis=0),8,axis=1),np.hypot(u,2*v))
    done=np.ones(1536,bool)
    done[105:981]=False
    pairs=[]
    offsets=[]
    for tick,budget in zip(CLOCK[5:],(120,129,125,124,122,120,125,125,95,34,32)):
        offsets.append(len(pairs))
        r=RADIUS[tick-370] if tick<380 else -1
        free=np.flatnonzero((~done)&(distance>=r))
        # Prefer contiguous spans to keep command overhead bounded.
        groups=np.split(free,np.where(np.diff(free)>1)[0]+1)
        for group in sorted(groups,key=len,reverse=True):
            if not len(group) or (len(group)<2 and r>0):
                continue
            if len(pairs)-offsets[-1]>=30 or budget<2:
                break
            block=group[:budget]
            done[block]=True
            budget-=block.size
            pairs.extend((int(block.min()),int(block.size)))
    assert done.all(),np.flatnonzero(~done)
    return pairs,offsets+[len(pairs)]


def iris(out):
    for k,b,n in (("oracle",1,1189),("prism",1190,142)):
        assert struct.unpack_from(">HH",(ASSET/(k+".tiles")).read_bytes(),4224)==(b,n*32)
    # The close-up still needs a blank table at A000 until the reveal.
    # Move 52 braid patterns to B400, just after the live scope. The
    # photosphere and its last glint use 1504..1519, above the new bank.
    braid=bytearray((ASSET/"prism.tiles").read_bytes())
    names=np.frombuffer(braid,">u2",count=2048,offset=128)
    bank=(names&2047)>=1280
    assert (names[bank]&2047).max()==1331
    names[bank]+=160
    ensure(out/"braid.tiles",bytes(braid))
    pairs,offsets=schedule(out)
    # A reusable chord per radius. Vertical scroll chooses the chord,
    # horizontal scroll moves its centre to the android's new eye position.
    y,x=np.mgrid[:256,:512]
    d=(np.abs(2*x-511)//2)-y
    shape=np.select([d<0,d==0,d==1,d<4,d==4,d<8,d==8,d<12,d==12,d<22,d==22,d<33],
                    [0,15,14,12,10,7,9,5,11,4,6,2],default=1)
    shape[0]=1
    names,bits=dedup(tiles(shape),np.full(2048,0xc000),64,1332)
    assert len(bits)<=54*32
    # Small diffraction cross, packed in sprite column order.
    y,x=np.abs(np.mgrid[-16:16,-16:16])
    clear=np.clip(np.maximum(1-np.hypot(x,y)/9,1-(np.minimum(x,y)*8+x+y)/17),0,1)
    star=np.where(clear>0,np.clip(np.rint(16*clear),2,15),0)
    blob=pack(tiles(star).reshape(4,4,64).transpose(1,0,2))
    seq=[CLOCK.index(t) if t in CLOCK else 255 for t in range(364,384)]
    text=[]
    for typ,tag,q in (("u8","iris_phase",seq),("u8","iris_r",RADIUS),
                      ("u16","iris_tasks",pairs),("u16","iris_at",offsets),
                      ("u16","iris_map",names.ravel()),("u16","iris_material",np.frombuffer(bits,">u2")),
                      ("u16","iris_glint",np.frombuffer(blob,">u2"))):
        values=",".join(str(int(v)) for v in q)
        text.append(f"static const {typ} {tag}[] = {{{values}}};\n")
    ensure(out/"eyelight.h","".join(text).encode("ascii"))

def sonar(out):
    """Two 256-pixel filaments. Their coordinates are played by the FM line."""
    y,x=np.mgrid[:8,-128:128]
    d=np.abs(x+.5)
    a=np.exp(-d/12)*7+5*np.exp(-d/34)
    a+=11*np.exp(-((d-5)/2.3)**2)+7*np.exp(-((d-20)/1.4)**2)
    a+=4*(d==32.5)+3*((d==45.5)&(y<3))+1*((d==51.5)&(y==0))
    a=np.where((d>7)&(d<14)&(x<0),a*.42,a)
    a=np.where(d>37,0,a)
    b=7*np.exp(-d/42)+8*np.exp(-((d-3)/10)**2)
    b+=4*np.cos(d*.59)*np.exp(-d/50)
    b+=3*((d>32)&(d<78)&(d%26<1))
    b=np.where(d>80,1,b)
    b[(d>34)&(d<52)&(x>0)]*=.4
    pattern=np.clip(np.rint(np.vstack((a,b))),0,15)
    row=np.arange(32)
    names=[]
    for i in range(32):
        alt=i>=16
        flag=(int(alt)*2+int((i&7) in (0,1,7)))<<13
        names.extend((1344+32*int(alt)+row)|flag)
    cold=np.array(colors("001 012 013 124 136 147 157 167 177 277 377 477 577 677 776 777 "
                         "001 012 035 135 145 156 176 276 377 477 577 677 776 775 776 777 "
                         "001 102 213 214 315 416 516 627 737 747 757 767 767 777 776 777 "
                         "001 103 114 124 225 326 427 537 647 757 767 777 776 775 776 777"))
    s=np.array([1,5,9])
    rgb=(cold[:,None]>>s)&7
    crest=[]
    for t in range(30):
        f=max(0,(t-19)/10)
        spectrum=rgb*(1-f)+(rgb.mean(1)[:,None]*.88+[0,1,3])*f
        crest.extend((np.clip(np.rint(spectrum),0,7).astype(int)<<s).sum(1))
    # Once the braids stop using per-line ink, let the portrait fall
    # into the same cobalt scale as the electrical echo.
    face=np.frombuffer((ASSET/"oracle.tiles").read_bytes()[:128],">u2")
    rgb=(face[:,None]>>s)&7
    luma=rgb@np.array([.24,.6,.16])
    tint=[]
    for i in range(10):
        f=i/9
        v=rgb*(1-f)+np.maximum(luma[:,None]*[.66,1.15,1.35]+[-1,0,1],0)*f
        shades=(np.clip(np.rint(v),0,7).astype(int)<<s).sum(1)
        shades[15]=0xeee
        tint.extend(shades)
    arrays=[]
    for tag,q in (("coil_tiles",np.frombuffer(pack(tiles(pattern)),">u2")),
                  ("coil_map",names),("coil_ink",crest),("coil_shift",tint)):
        arrays.append("static const u16 "+tag+"[]={"+",".join(str(int(v)) for v in q)+"};\n")
    ensure(out/"sonar.h","".join(arrays).encode("ascii"))


def rings(out):
    """Gather a radial light profile into one perspective quadrant.
    No waves are stored here. The surface evolves on the 68000."""
    import colorsys
    y,x=np.mgrid[:24,:96:2]
    r=np.rint(np.hypot(x+1,(y+.5)*4)/2).astype(int)
    r[r>=48]=48
    src=r.reshape(3,8,12,4).transpose(2,0,1,3).ravel()
    # A row steps outward at most one radius per pair. Consecutive
    # samples come from either alignment of the profile. A repeated
    # radius comes from the duplicated byte at the end of the buffer.
    asm=[]
    def at(k):
        return k+(51 if k&1 else 0)
    for a,b,c,d in src.reshape(-1,4):
        if a==48:
            asm.append("    move.l d0,(a1)+")
        elif a+3==d:
            asm.append(f"    move.l {at(a)}(a0),(a1)+")
        else:
            for m,n in ((a,b),(c,d)):
                assert n-m in (0,1)
                base=at(m) if m!=n else 104+2*m
                addr="d0" if m==48 else f"{base}(a0)"
                asm.append(f"    move.w {addr},(a1)+")
    ensure(out/"ripples.inc",("\n".join(asm)+"\n").encode("ascii"))
    sky=np.frombuffer((ASSET/"horizon.tiles").read_bytes(),">u2",count=64).astype(int)
    source=((sky[:,None]>>np.array([1,5,9]))&7)/7
    dyes=[]
    for level in range(25):
        for i,col in enumerate(source):
            h,s,v=colorsys.rgb_to_hsv(*col)
            delta=level*(-6 if i<48 else 4)
            if i<48 and v<.4:
                delta*=.25
            rgb=colorsys.hsv_to_rgb((h+delta/360)%1,s,v)
            dyes.append(np.rint(np.array(rgb)*7).astype(int)@[2,32,512])
    assert np.array_equal(dyes[:64],sky)
    ensure(out/"afterglow.pal",words(dyes))
    # One 68000 byte table per title flash strength. The same byte
    # maps either blue by itself or the red and green pair together.
    v=np.arange(256)
    def exposed(x,j):
        return 14^((((14^x)*(16-j)+16)>>4)&14)
    table=np.array([exposed(v&14,j)+(exposed((v>>4)&14,j)<<4) for j in range(1,9)])
    ensure(out/"flash.bin",table.astype(np.uint8).tobytes())


def sunrise(out):
    """Analytic chords for the returning sun. No frame sequence."""
    y,x=np.mgrid[0:64,0:64]+.5
    r=np.hypot(x,y)
    a=np.arctan2(y,x)
    # One quadrant of the fine corona and one diffraction cross.
    w=1.5+np.cos(8*a)*.5+np.sin(73*a)**6*1.35+.8*np.sin(107*a)**10
    light=np.where(r<54.6,0,np.exp(-abs(r-55.6)/w))
    corona=np.where(light>.09,8+np.clip(np.rint(light*3.7),0,3),0)
    def sprite(p):
        l=p.shape[0]//32
        return pack(tiles(p).reshape(l,4,l,4,64).transpose(0,2,3,1,4))
    y,x=np.abs(np.mgrid[-16:16,-16:16])
    shine=np.maximum(np.exp(-np.hypot(x,y)/4),np.exp(-np.minimum(x,y)/.68)*(1-(x+y)/20))
    spark=np.where(shine>.08,8+np.clip(np.rint(shine*5.7),0,3),0)
    edge=sprite(corona)+sprite(spark)
    assert len(edge)==80*32
    # The distance from either limb encodes a warm plasma gradient.
    # At totality the zero-width chord needs to be transparent.
    y,x=np.mgrid[:64,:512]
    d=y-np.abs(x+.5-256)
    v=np.interp(d,[-15,-8,-4,-1,0,1,3,5,12,17,28],[0,1,2,4,7,9,10,12,13,14,15])
    q=np.where(x<256,x,511-x)
    fine=(q%2)*.44+(y%2)*.38-.41
    disc=np.where(y,np.clip(np.rint(v+fine),0,15),0)
    table,gfx=dedup(tiles(disc),np.full(512,0x6000),64,1320,rows=8)
    assert len(gfx)<=216*32
    # Sixteen light steps. The hot exposed limb cools to the amber of
    # the sun behind it while the three background banks open up.
    def unpack(p):
        return (np.asarray(p,dtype=int)[:,None]>>np.array([1,5,9]))&7
    sunset=unpack(np.frombuffer((ASSET/"horizon.tiles").read_bytes(),">u2",count=48))
    plasma=unpack(colors("000 101 201 401 511 621 721 731 741 752 753 763 764 765 776 777"))
    dawn=np.array([5,4,2])
    fade=[((sunset*s+8)//16)@[2,32,512] for s in range(17)]
    star=[((plasma*(16-s)+dawn*s+8)//16)@[2,32,512] for s in range(17)]
    ensure(out/"sunrise.bin",edge+words(table)+gfx+words(fade)+words(star))
    ensure(out/"sunrise.h",("#define SOLAR_BYTES %d\n"%len(gfx)).encode("ascii"))


def exposure(out):
    """Rank the film codebook by first use. Put the first 379 patterns
    in the two free areas between the live spiral and its particle atlas.
    Only the word references change. The visible film data stays intact."""
    data=bytearray((ASSET/"medusa.vq").read_bytes())
    hot_at=128+1023*32+32768
    hot=np.frombuffer(data,">u2",count=128,offset=hot_at)
    offsets=np.frombuffer(data,">u4",count=384,offset=hot_at+256)
    start=hot_at+256+384*4
    order={}
    rows=[]
    literals=[]
    for frame,off in enumerate(offsets):
        begin=start+int(off)
        total,commands=struct.unpack_from(">HH",data,begin)
        p=begin+4+6*total
        lit=p+commands
        count=0
        if not frame:
            assert total==184
        for y in range(28):
            if not frame:
                rows.extend((p-start,lit-start,1024+count))
            left=40
            while left:
                command=data[p]
                p+=1
                if command<128:
                    order.setdefault(int(hot[command])&1023,frame)
                    left-=1
                elif command<144:
                    count+=1
                    left-=1
                else:
                    same=command<192
                    n=command-(143 if same else 191)
                    left-=n
                    for _ in range(1 if same else n):
                        tile=struct.unpack_from(">H",data,lit)[0]
                        order.setdefault(tile&1023,frame)
                        literals.append(lit)
                        lit+=2
                assert left>=0
        assert count==total
    for i in range(1,1024):
        order.setdefault(i,384)
    assert len(order)==1023
    permutation=np.array(list(order.keys()))
    slots=np.r_[389:560,816:1024,1:389,560:816]
    mapping=np.zeros(1024,dtype=int)
    mapping[permutation]=slots
    source=np.frombuffer(data,np.uint8,count=1023*32,offset=128).reshape(1023,32)
    source[slots-1]=source[permutation-1]
    for dst in (hot,np.asarray(literals)):
        if dst is hot:
            hot[:]=(hot&0xfc00)|mapping[hot&1023]
        else:
            words=np.frombuffer(data,">u2")
            idx=dst//2
            a=words[idx]
            assert not (a&1024).any()
            words[idx]=(a&0xfc00)|mapping[a&1023]
    # 24 new static tiles per decoded frame. Even PAL's skipped frames
    # get their patterns in time. Stop for the one partial transfer.
    for rank,first in enumerate(order.values()):
        if rank>=379:
            behind=rank-379
            packet=behind//24 if behind<388 else 17+(behind-388)//24
            assert packet*1.2<=first, (rank,packet,first)
    ensure(out/"exposure.vq",data)
    y,x=np.mgrid[:56,:40]
    x=x*4+2
    y=y*2+1
    r=np.hypot(x,y)
    twist=4*np.arctan2(y,x)+.098*r
    distance=r*(1+.26*np.sin(twist)+.09*np.sin(2*twist))
    byte=((y//16)*20+x//8)*64+(y//2%8)*8+(x//4%2)*4
    order=byte.ravel()[np.argsort(distance.ravel())]
    assert sorted(order)==list(range(0,8960,4))
    names="static const u16 camera_rows[]={"+",".join(map(str,rows))+"};\n"
    ensure(out/"exposure.h",names.encode("ascii"))
    ensure(out/"whorl.bin",order.astype(">u2").tobytes())


def filaments(out):
    """Repack only colours. The 68000 will isolate the moving animal."""
    data=(ASSET/"medusa.vq").read_bytes()
    offsets=np.frombuffer(data,">u4",count=384,offset=128+1023*32+32768+256)
    start=128+1023*32+32768+256+384*4
    for frame in (366,367):
        assert struct.unpack_from(">H",data,start+int(offsets[frame]))[0]<=166
    n=start+int(offsets[368])
    ensure(out/"reel.h",("#define FILM_END %d\n"%n).encode("ascii"))
    s=np.array([1,5,9])
    pal=np.frombuffer(data,">u2",count=64).astype(int).reshape(4,16)
    p=np.vstack([pal,pal])
    rgb=(p[:,:,None]>>s)&7
    ramp=colors("000 012 024 135 236 347 467 677 777 214 514 724 754 777 777 777")
    ink=(np.array(ramp)[:,None]>>s)&7
    v=rgb.astype(float)
    v[:4]*=.51
    r,g,b=v.transpose(2,0,1)
    y=r*.29+g*.58+b*.13
    index=np.clip(np.rint(y*1.17),1,8)
    index=np.where((r>g+1)&(r>b-.4),8+np.clip(np.rint(y*.75),1,5),index)
    index=np.where(((r<.6)&(g<=1.05)&(b<=2.1))|(y<.85),0,index).astype(int)
    index[:,0]=0
    a=np.arange(256)
    mapping=np.vstack([(index[:,a>>4]<<4)|index[:,a&15],(index[:,a&15]<<4)|index[:,a>>4]])
    ensure(out/"filament.lut",mapping.astype(np.uint8).tobytes())
    # Match the video to one transparent palette before lifting it to sprites.
    target=ink[index]
    target[:4]=np.minimum(target[:4]*2,7)
    tones=[]
    for i in range(1,9):
        f=i/8
        # Changing a film colour affects both ordinary and shadow pixels.
        mix=target[4:]*.85+target[:4]*.15
        mix[0,:3]=0
        mix[:,0]=0
        tones.extend(np.rint(rgb[:4]*(1-f)+mix*f).astype(int).reshape(64,3)@[2,32,512])
    text="static const u16 luminous[]={"+",".join(map(str,ramp))+"};\n"
    text+="static const u16 separation[]={"+",".join(map(str,tones))+"};\n"
    ensure(out/"filament.h",text.encode("ascii"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--only")
    args=parser.parse_args()
    parts=json.loads((args.out/"program.json").read_text())
    rings(args.out)
    if any(name=="fracture" and not lead for _,name,_,lead in parts):
        iris(args.out)
    if any(name=="siren" and not lead for _,name,_,lead in parts):
        sonar(args.out)
    if any(name=="medusa" and not lead for _,name,_,lead in parts):
        filaments(args.out)
    if any(name=="maelstrom" and not lead for _,name,_,lead in parts):
        exposure(args.out)
    if any(name=="coda" and not lead for _,name,_,lead in parts):
        sunrise(args.out)
