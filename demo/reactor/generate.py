"""Reusable surface samples and arithmetic for the induction chamber."""
import argparse
from pathlib import Path
import math
import struct
import sys
import numpy as np
import chamber


COUNT=56
BINS=20
RADIUS=16
RANGE=RADIUS+3
LENGTHS=(8,10.5,12,15)
SPEED_BINS=(9,16,22)
FOLD_SPEED=2
RANK_STRIDE=18
# The star keeps the nearest sample in every cell. Its strokes need less
# overlap than those that are sorted by the name word alone.
STAR_LENGTHS=(9,10,11,13)
# From the name table to the table of distances in reactor.c.
NEAR=6318


def write(path,data):
    if isinstance(data,str):
        data=data.encode("ascii")
    if not path.exists() or path.read_bytes()!=data:
        path.write_bytes(data)


def words(values):
    return np.asarray(values).astype(">u2").tobytes()


def patterns(tiles):
    return ((tiles[:,:,::2]<<4)|tiles[:,:,1::2]).astype(np.uint8).tobytes()


def film(theta,d):
    """Two bands of reflected light on a unit-radius tube.

    Keep the brightest part close to the axis even end-on. The sky
    reflection still tracks the normal, but stays inside the rolled lip.
    """
    r=np.abs(d)
    f=d*np.sin(theta)
    softbox=d+.115*np.sin(theta)
    key=np.minimum(8,np.rint(2.3+6.18*np.exp(-((softbox/.345)**2))-.72*f))
    b=r+.128*f
    rim=np.rint(9.15+(3.61+1.62*f)*np.exp(-((b-.761)/.134)**2))
    ink=np.where(b<.586,key,rim)
    ink=np.where(r>.906,3,ink)
    ink=np.where(r>.943,2,ink)
    ink=np.where(r>.981,1,ink)
    return np.where(r>1,0,ink).astype(np.uint8)


# Insert cap patterns next to their peers in the distance ordering. Their
# X flip stays set like every other close sample. The stored pixels undo it.
CAPS=tuple(sorted(((x,y) for x in range(-7,8,2) for y in range(-7,8,2)
                   if x*x+y*y<=74),key=lambda p:-math.hypot(*p)))
CAP_BAND=[2*(RANGE-round(math.hypot(x,y))) for x,y in CAPS]
ATLAS=(2*RANGE+1)*BINS+len(CAPS)


def cap_index(i):
    return 1+BINS*CAP_BAND[i]+i


def cap_reference(u,v):
    # Quantize the centre to a two-pixel grid. The lookup is used only
    # when building stencils. There is no search during playback.
    i=min(range(len(CAPS)),key=lambda i:(CAPS[i][0]-u)**2+(CAPS[i][1]-v)**2)
    return cap_index(i)|0x800


def reference(angle,distance,good=False):
    a=BINS-angle if good else angle
    if a//BINS&1:
        distance=-distance
    priority=2*(RANGE-abs(distance))+(distance<0)
    assert 0<=priority<=2*RANGE
    bias=sum(b<=priority for b in CAP_BAND)
    return (1+bias+priority*BINS+a%BINS)|(0x800 if good else 0)


def patterns3d():
    data=np.zeros((ATLAS,8,8),dtype=np.uint8)
    y,x=np.mgrid[0:8,0:8]-3.5
    for angle in range(BINS):
        a=angle*math.pi/BINS
        h=x*math.cos(a)+y*math.sin(a)
        for r in range(-RANGE,RANGE+1):
            slot=reference(angle,r)
            data[slot-1]=film(a,(h+r)/RADIUS)
    for i,(u,v) in enumerate(CAPS):
        r=np.hypot(u-x,v+y)
        data[cap_index(i)-1]=film(np.arctan2(v+y,u-x),r/RADIUS)
    return data


def tiles(out):
    data=patterns3d()
    room=chamber.emit(out,write,words,patterns,ATLAS)
    write(out/"rx_tiles.bin",patterns(data)+room)
    return ATLAS+len(room)//32


def stamp(a,x,y):
    theta=a*math.pi/BINS
    normal=math.cos(theta),math.sin(theta)
    cells=[]
    core={}
    if x>=4: x-=8
    if y>=4: y-=8
    for j in range(-4,5):
        for i in range(-4,5):
            u,v=i*8+4-x,j*8+4-y
            if a<BINS:
                r=u*normal[0]+v*normal[1]
                s=abs(u*normal[1]-v*normal[0])
                direction=a
            elif a==BINS:
                # At a turn that faces the eye the projected tangent
                # vanishes. Close it with a rounded cap.
                r=math.hypot(u,v)
                s=0
                direction=round(math.atan2(v,u)*BINS/math.pi)
            elif a>=BINS+3:
                # A short arc through the sample. Evaluate the normal and
                # signed distance separately at each covered cell.
                alpha=(a-BINS-3)*math.tau/16
                dx,dy=math.cos(alpha),math.sin(alpha)
                h=14+u*dx+v*dy
                along=v*dx-u*dy
                r=math.hypot(h,along)-14
                local=math.atan2(along,h)
                s=abs(local)*14
                direction=round((alpha+local)*BINS/math.pi)
            else:
                # The helical rails turn back on themselves. Use a
                # circular arc of the local curvature at these two folds.
                sign=-1 if a==BINS+1 else 1
                bend=18
                h=bend+sign*u
                r=math.hypot(h,v)-bend
                s=abs(math.atan2(v,h))*bend
                direction=round(math.atan2(v,sign*h)*BINS/math.pi)
            centre=i in (-1,0) and j in (-1,0)
            span=LENGTHS[1] if a>BINS and not centre else LENGTHS[-1]
            if a>=BINS+3:
                span=8
            if abs(r)<RANGE+.5 and (s<span or centre):
                distance=round(r)
                if a==BINS and r<8.5:
                    ref=cap_reference(u,v)
                else:
                    # Near a bend, adjacent strokes can both cover the
                    # centre of a tile. Give both the flip-bit preference
                    # out to about half a tile diagonal, letting distance
                    # resolve the overlap instead of clipping the highlight.
                    ref=reference(direction,distance,s<5.5 and abs(distance)<15)
                # Cells containing only a sliver of this surface yield to
                # a neighbouring strand, even in the same VDP depth plane.
                if abs(distance)>=15:
                    ref-=0x8000
                offset=j*128+i*2
                if centre:
                    core[offset]=ref&65535
                else:
                    cells.append((s,ref&65535,offset))
    return [core[k] for k in (-130,-128,-2,0)],sorted(cells)


def reach(offset,x,y):
    """Whole pixels from the sample to the centre of a cell."""
    if x>=4: x-=8
    if y>=4: y-=8
    i,j=(offset+64)%128-64,(offset+64)//128
    return round(math.hypot(i*4+4-x,j*8+4-y))


def kernels(out):
    stride=12
    pointers=[]
    stream=bytearray()
    ranked=[]
    max_count=0
    for a in range(BINS+3+16):
        for y in range(8):
            for x in range(8):
                pointers.append(len(stream))
                core,cells=stamp(a,x,y)
                max_count=max(len(cells),max_count)
                counts=[sum(s<l for s,k,t in cells) for l in LENGTHS]
                if a<=BINS:
                    near=[sum(s<l for s,k,t in cells) for l in STAR_LENGTHS]
                    ranked.append((near,bytes(reach(o,x,y) for s,k,o in cells[:near[-1]])))
                stream+=struct.pack(">4h",*(-stride*c for c in counts))
                stream+=struct.pack(">4H",*core)
                previous=0
                for s,tile,offset in cells:
                    # Increment the 68000's destination address so both
                    # the depth test and its store can use simple indirect
                    # addressing. Every speed draws a prefix of this path.
                    stream+=struct.pack(">Hh",tile,offset-previous)
                    previous=offset
    polar=[]
    for x in range(64):
        for y in range(64):
            u=x-64 if x>=32 else x
            v=y-64 if y>=32 else y
            # Slot 30 lies outside all four paths' slope range. The last
            # movement uses it as a second view of the nine-pixel slope.
            if v==30:
                v=9
                if abs(u)<=FOLD_SPEED:
                    polar.append(0xc000|(BINS+1)*256|1)
                    continue
            speed=math.hypot(u,v)
            angle=round(math.atan2(-u,v)*BINS/math.pi)%BINS if speed>=4 else BINS
            packed=angle*256+sum(speed>=m for m in SPEED_BINS)
            if 4<=speed<8.6:
                # D3 holds both the straight stroke and a short arc.
                # Orient its normal toward the positive dominant axis. The
                # two bits below it still give the shortest straight stroke.
                normal=round(math.atan2(-u,v)*8/math.pi)
                use_y=abs(u)>abs(v)
                if (-u if use_y else v)<0:
                    normal+=8
                packed|=0x8000|(0x80 if use_y else 0)|(normal&15)<<2
            polar.append(packed)
    write(out/"rx_polar.bin",words(polar))
    write(out/"rx_stamps.bin",stream)
    rows=[f"    .equ RX_ARC,{(BINS+3)*256}",f"    .equ RX_MAX,{max_count}",f"    .equ RX_STRIDE,{stride}","rx_refs:"]
    for i in range(0,len(pointers),4):
        rows.append("    .long "+",".join(f"rx_stamps+{k}" for k in pointers[i:i+4]))
    # Mirrored strokes visit their cells at the same distances. Most of
    # these lists are shared.
    ranks=bytearray(reach(o,x,y) for y in range(8) for x in range(8)
                    for o in (-130,-128,-2,0))
    places={}
    near_max=max(near[-1] for near,path in ranked)
    rows.append("rx_pairs:")
    for at,(near,path) in zip(pointers,ranked):
        item=struct.pack(">4h",*(RANK_STRIDE*(near_max-c) for c in near))+path
        if item not in places:
            places[item]=len(ranks)
            ranks+=item+bytes(len(item)&1)
        rows.append(f"    .long rx_stamps+{at+8},rx_ranks+{places[item]}")
    rows.insert(0,f"    .equ RX_NEAR,{NEAR}")
    rows.insert(0,f"    .equ RX_NEAR_MAX,{near_max}")
    rows.insert(0,f"    .equ RX_RANK_STRIDE,{RANK_STRIDE}")
    write(out/"rx_ranks.bin",ranks)
    write(out/"rx_dispatch.inc","\n".join(rows)+"\n")


def curves(out):
    table=[]
    # A negative amplitude starts half a turn later in the same row.
    # Keep one and a half periods so both signs can address a full turn.
    rows=[abs(k)*3*COUNT+(COUNT if k<0 else 0) for k in range(-108,109)]
    for value in range(109):
        table.extend(round(256*value*math.sin(math.tau*j/COUNT))
                     for j in range(3*COUNT//2))
    write(out/"rx_rows.bin",words(rows))
    write(out/"rx_wave.bin",words(table))
    code=[f"    .equ RX_COUNT,{COUNT}","    .equ RX_STEP,(RX_COUNT+4)*2"]
    quarter=COUNT//4
    # Once the loops open, the camera looks straight across the rails.
    # Y is a linear grid. Put the constant spacing straight into the code.
    line=[4*math.floor(128.5+243*(j/(COUNT//2-1)-.5)) for j in range(COUNT//2)]
    code+=["    .macro rx_line"]
    for k in range(2):
        if k:
            code+=["    addq.l #4,a5"]
        for i in range(0,len(line),2):
            code+=[f"    move.l #{line[i]*65536+line[i+1]},(a5)+"]
    code+=["    .endm"]
    code+=["    .macro rx_fold"]
    for i in range(COUNT//2):
        code+=[f"    move.w {(i+quarter)*2}(a0),d0","    add.w d1,d0",
               "    add.w d2,d1","    lsr.w #6,d0","    and.w d4,d0",
               "    move.w d0,RX_COUNT+4(a5)","    move.w d0,(a5)+"]
    code+=["    lea RX_COUNT+4(a5),a5","    .endm"]
    for form in ("trefoil","link","iris","helix"):
        code+=["    .macro rx_"+form]
        if form=="link":
            code.append(f"    move.w {quarter*2}(a0),d3")
        # A half turn negates the odd harmonics and keeps the even ones.
        # Compute both points with one fetch from each basis row.
        for i in range(COUNT//2):
            phases={
                "trefoil":[i,i+quarter,2*i,2*i+quarter,3*i],
                "link":[quarter,2*i,2*i+quarter,2*i+quarter,6*i],
                "iris":[i,i+quarter,4*i,4*i+quarter,5*i],
                "helix":[i,i+quarter,3*i,3*i+quarter,i],
            }[form]
            odd={"link":(0,3,4),"helix":(0,1,2,3)}.get(form,(0,1,4))
            for dest,part in enumerate((odd,[k for k in range(5) if k not in odd])):
                if form=="helix" and dest:
                    code.append("    move.w d5,d1")
                    continue
                for j,k in enumerate(part):
                    op="move" if j==0 else "add"
                    src="d3" if form=="link" and k==0 else f"{2*(phases[k]%COUNT)}(a{k})"
                    code.append(f"    {op}.w {src},d{dest}")
            if form!="helix":
                code.append("    add.w d5,d1")
            code+=["    move.w d1,d2","    sub.w d0,d1","    add.w d2,d0",
                   "    lsr.w #6,d0","    lsr.w #6,d1","    and.w d4,d0","    and.w d4,d1",
                   "    move.w d1,RX_COUNT+4(a5)","    move.w d0,(a5)+"]
        code+=["    lea RX_COUNT+4(a5),a5"]
        code+=["    .endm"]
    write(out/"rx_basis.inc","\n".join(code)+"\n")
    lut=[]
    for x in range(256):
        lut.extend([4*(x&7),2*((x+4)>>3)])
    for y in range(256):
        lut.extend([32*(y&7),128*((y+4)>>3)])
    for coat in range(4):
        for z in range(256):
            d=z-256 if z>=128 else z
            depth=1+(d>=-30)+(d>=30)
            pal=[depth,1+(d>=-42),3,depth][coat]
            lut.extend([0x8000|(pal<<13),0 if d>=0 or coat==3 else 64])
    write(out/"rx_coords.bin",words(lut))
    write(out/"rx_turn.bin",words([round(256*math.sin(i*math.tau/1024)) for i in range(1024)]))
    # One long spline and two short ones share the point array, with
    # tangent guards between them. The trailing lights read three
    # neighbours on either side without a wrap test in the inner loop.
    half=COUNT//2
    chain=list(range(1,half+1))+list(range(half+3,COUNT+3))
    routes=[]
    for path in (chain,chain[:half],chain[half:]):
        routes.extend(path[-3:]+path+path[:3])
    write(out/"rx_paths.bin",words(routes))
    pieces=[0,16,32,48,32|0x1000,16|0x1000,0x1000]
    lamps=[ATLAS+449+offset+(64 if level>=7-i else 0)
           for level in range(8) for i,offset in enumerate(pieces)]
    write(out/"rx_meters.bin",words(lamps))


def cues(out):
    """Keep note onsets, pitch and gate length from the actual FM part."""
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"music"))
    import compose
    events=[]
    class Recorder:
        def note(self,lane,t,length,pitch,*args,**kw):
            events.append((t-9216,lane,round(pitch),length))
        def impact(self,t,chord):
            events.append((t-9216,2,chord[0],23))
        def drum(self,*args,**kw): pass
        def hiss(self,*args,**kw): pass
        def accent(self,*args,**kw): pass
        def tone(self,*args,**kw): pass
    compose.reactor(Recorder())
    assert all(0<=t<768 and 0<=lane<5 for t,lane,n,l in events)
    events.append((65535,0,0,0))
    write(out/"rx_notes.bin",b"".join(struct.pack(">HHBB",t,lane,int(n),length)
                                        for t,lane,n,length in sorted(events)))
    # Align the charges at the changes of topology. In the first pose a
    # double turn becomes two single turns. At the second cut the camera
    # roll changes from 288 to 768. Meet each open rail near its equator.
    # The only data retained are three phase constants per voice.
    constants=[]
    for lane,name in ((1,"LOW"),(3,"HIGH")):
        notes={t:p for t,l,p,n in events if l==lane}
        pitch=flight=0
        sign=1 if lane==1 else -1
        for t in range(577):
            pitch=notes.get(t,pitch)
            if t:
                flight+=pitch+12
            phase=flight if lane==1 else 4096-flight
            if t==192:
                offset=phase%8192
        end=phase+offset-3840
        target=6144 if lane==1 else 2048
        step=sign*round(((target-end)*sign%8192)/384)
        rail=-sign*2*(end+384*step)
        constants+= [f"#define RX_{name}_OFFSET {offset}",
                     f"#define RX_{name}_STEP ({step})",
                     f"#define RX_{name}_RAIL {(flight+rail)%8192}"]
    return "\n".join(constants)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    out=parser.parse_args().out
    count=tiles(out)
    assert count<1536
    kernels(out)
    curves(out)
    phases=cues(out)
    write(out/"reactor.h",f"""#define RX_COUNT {COUNT}
#define RX_TILES {count}
#define RX_NEAR {NEAR}
{phases}
""")


if __name__=="__main__":
    main()
