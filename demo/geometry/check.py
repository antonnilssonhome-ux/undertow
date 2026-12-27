"""Verify the span and projection budgets at every possible song tick.

Run after build.py and pass the same output directory. This tool is a host
test only. It never writes the ROM, artwork, camera marks or generated code.
"""
import argparse
from itertools import accumulate
from pathlib import Path
import re
import math
import struct


def array(text, name):
    source=text.split(name,1)[1].split("};",1)[0].split("{",1)[1]
    return [tuple(map(int,re.findall(r"-?\d+",line))) for line in re.findall(r"{([^}]*)}",source)]


def q(a,b):
    return (a*b+128)>>8


turn=[round(256*math.sin(math.tau*i/1024)) for i in range(1024)]


def wave(a):
    return turn[4*a&1023]


def check_carry():
    # ADD.L advances the split edge. ADDX.B then brings the carry
    # into the low byte, independently of the middle two guard bytes.
    for dx in range(-71,72):
        for height in range(1,64):
            step=round(256*dx/height)
            increment=((step&255)<<24)|((step>>8)&255)
            for start in (max(0,-dx),71-max(0,dx)):
                word=0x80000000+start
                for n in range(height):
                    expected=start+((128+n*step)>>8)
                    assert word&255==expected,(dx,height,start,n)
                    total=word+increment
                    word=(total&0xffffff00)|((total+(total>>32))&255)


def camera(t,keys,up=False,lever=0):
    f=(t%48*256+24)//48
    u=q(f,f)
    v=q(f,u)
    weights=(-f+2*u-v,512-5*u+3*v,f+4*u-3*v,v-u)
    marks=keys[t//48:t//48+4]
    assert len(marks)==4
    vals=[(sum(a*b for a,b in zip(w,weights))+256)>>9 for w in zip(*marks)]
    yaw,pitch,roll,x,y,d=vals
    if lever:
        edge=max(0,min(t-12,(684 if up else 1056)-t))
        f=max(-edge,min(lever,edge))
        yaw+=2*f
        pitch+=f//2
        roll-=3*f
        x+=f
        y-=f
        if f<0:
            y+=(f-2)//4
        d+=5*abs(f)
        if up:
            d+=q(24*min(abs(f),6),max(0,min(32,192-t)))
            w=max(0,min(32,t-352))
            roll+=q(16*w,f)
            y+=q(4*w,f)
    sy,cy,sp,cp,sr,cr=[turn[n&1023] for n in (yaw,yaw+256,pitch,pitch+256,roll,roll+256)]
    u=q(sy,sp)
    v=q(cy,sp)
    matrix=(((q(cy,cr)+q(u,sr))>>1,q(cp,sr)>>1,(q(sy,cr)-q(v,sr))>>1),
            ((q(cy,sr)-q(u,cr))>>1,-q(cp,cr)>>1,(q(sy,sr)+q(v,cr))>>1),
            (-q(sy,cp)>>1,sp>>1,q(cy,cp)>>1))
    if t>1104:
        x-=q(wave((t-1104)*8//3),27)
        if t>1122:
            scale=256-3*(t-1122)
            matrix=tuple(tuple(q(z,scale) for z in v) for v in matrix[:2])+matrix[2:]
    assert all(-132<=k<132 for row in matrix for k in row)
    return matrix,x,y,d


def project(t,up,keys,model,lever=0):
    matrix,x,y,d=camera(t,keys,up,lever)
    phase=t*4 if up and t<384 else t*8//3
    bend=[(0,0,0)]
    for side in (-1,1):
        for k in (75,139,185,249):
            a=phase+side*16-(k>>2)
            s=wave(a)
            bend.append((-side*q(q(17,k),q(s,s)),q(q(52,k),s),-q(q(10,k),wave(a+12))))
    assert all(-56<=k<=64 for v in bend for k in v)
    points=[tuple(v[i]+bend[v[3]][i] for i in range(3)) for v in model]
    flex=max(0,(762-t)*16//3) if up and t>714 else 256
    for j in range(1,11):
        points.append((q(q(j*2,wave(phase-j*19)),flex),
                       1+q(q(j,wave((phase>>1)+j*15)),flex),-64-10*j))
    projected=[]
    for v in points:
        hx,hy,hz=[sum(a*b for a,b in zip(v,row)) for row in matrix]
        assert all(-32768<=k<=32767 for k in (hx,hy,hz))
        depth=d-(hz>>7)
        assert 4<=depth<1024, (t,depth)
        scale=round(240*512/depth)
        projected.append((x+((hx*scale+32768)>>16),y+((hy*scale+32768)>>16)))
    return projected


def measure(t,up,points,model,root,mesh,hull=None):
    body=points[:len(model)]
    assert all(0<=x<320 and 0<=y<224 for x,y in body), t
    if up and t>=417:
        # Allow four extra lines for the wing lights above the mirror.
        assert max(y for x,y in points)<=124, t
    tail=[body[root]]+points[len(model):]
    for a,b in zip(tail,tail[1:]):
        assert all(abs(u-v)<32 for u,v in zip(a,b)), t
        assert 0<min(a[0],b[0])+120<=max(a[0],b[0])+124<512, t
    rows=[[40,0] for i in range(28)]
    maxwidth=height=lines=0
    for i,j,k,material in mesh:
        assert material%16<11
        a,b,c=sorted([points[i],points[j],points[k]],key=lambda v:v[1])
        xl=min(a[0],b[0],c[0])&-8
        xr=max(a[0],b[0],c[0])
        if a[1]==c[1] or xl==xr:
            continue
        height=max(height,c[1]-a[1])
        maxwidth=max(maxwidth,xr-xl)
        lines+=c[1]-a[1]
        assert height<64 and maxwidth<72, (t,maxwidth,height)
        for r in range(a[1]//8,(c[1]+7)//8):
            rows[r][0]=min(rows[r][0],xl//8)
            rows[r][1]=max(rows[r][1],(xr+7)//8)
        for p,q in ((a,b),(b,c),(a,c)):
            n=q[1]-p[1]
            if not n:
                continue
            delta=round(256*(q[0]-p[0])/n)
            # A linear DDA has its extrema at the ends. Check the last
            # included sample along with the exact vertex at its start.
            last=((p[0]-xl)*256+128+delta*(n-1))>>8
            assert 0<=last<=xr-xl, (t,last)
    cells=sum(max(0,r-l) for l,r in rows)
    maximum=(64 if t>=696 else 224) if up else 304
    if not up and t>=1068:
        maximum=110 if t<1143 else 61
        if t>=1092 and hull is not None:
            for y,(left,right) in enumerate(rows):
                for x in range(left,right,4):
                    hull.append((y*8,min(4,right-x)*8))
            assert 0<len(hull)<=32, (t,len(hull))
    assert 0<cells<=maximum, (t,cells)
    return cells,lines,maxwidth,height


def lighting(out,header):
    indices={k:int(i) for k,i in re.findall(r"#define GEO_(\w+) (\d+)",header)}
    data=(out/"lamps.h").read_text().split("link_angle[1024] = {",1)[1]
    sizes=[16 if int(v)>=128 else 8 for v in re.findall(r"\d+",data.split("};",1)[0])]
    specks=(out/"ray_specks.bin").read_bytes()
    motes=list(struct.iter_unpack(">5h",specks[:240]))
    radii=struct.unpack_from(">256h",specks,240)
    plasma=list(struct.iter_unpack(">5H",(out/"ray_plasma.bin").read_bytes()))
    assert len(sizes)==1024 and len(motes)==len(plasma)==24
    return indices,sizes,motes,radii,plasma


def sprite_load(t,clock,up,points,assets,hull=()):
    # Test the hull and every possible neighbouring particle phase.
    # Count the entire width of each sprite, including transparent pixels.
    ids,sizes,motes,radii,plasma=assets
    lines=[0]*225
    def add(y,w=8,h=8):
        begin=max(0,y)
        end=min(224,y+h)
        if begin<end:
            lines[begin]+=1+64*w
            lines[end]-=1+64*w

    mirror=up and t>=417
    for y,width in hull:
        add(y,width)
    for k in ("L_TIP","R_TIP","L_RIDGE","R_RIDGE","L_HORN","R_HORN","L_HOOK","R_HOOK","KEEL"):
        if t>=1132 and k not in ("L_TIP","R_TIP","KEEL"):
            continue
        add(points[ids[k]][1]-4,24 if k in ("L_TIP","R_TIP","KEEL") else 8)
    y=points[-1][1]
    add(y-4)
    if mirror:
        add(252-y)
    tail=[points[ids["ROOT"]]]+points[ids["POINT_COUNT"]:]
    for (x,y),(xx,yy) in zip(tail,tail[1:]):
        d=sizes[abs(y-yy)*32+abs(x-xx)]
        row=(y+yy)//2-d//2
        add(row,d,d)
        if mirror:
            add(256-d-row,d,d)
    if not up:
        phase=clock if clock<384 else 3*clock-768 if clock<768 else clock+768
        for offset,dy,_,_,_ in motes:
            i=(offset//2+phase)&255
            shift=4 if 384<=clock<768 and i>=203 else 0
            add(108+((dy*radii[i])>>16)-shift,8+2*shift,8+2*shift)
    elif clock<416:
        for speed,offset,link,_,_ in plasma:
            add(((offset+clock*speed)&255)-16,8+((link>>10)&3)*8,8+((link>>8)&3)*8)
    else:
        for i in range(8):
            add(8+(i*19&31)+(wave(clock+i*57)>>6))
        for band in (1,37,74,16,53,90,27,64,11,48,85,32,69,6,43,80):
            add(124+band,16)
    phase=clock if up or clock<768 else (clock-768)//2
    axis=512-2*wave(phase*16//3+64)
    for k in ("L_","R_"):
        track=[points[ids[k+part]][1] for part in ("HORN","JAW","EDGE","WRIST","TIP")]
        pos=1024-axis if k=="R_" and not up and 384<=clock<768 else axis
        i=min(3,pos//256)
        y=track[i]+q(track[i+1]-track[i],pos-256*i)
        add(y-4,24)
        if mirror:
            add(252-y,24)
    counts=list(accumulate(lines))
    count=max(v&63 for v in counts)
    width=max(counts)>>6
    assert count<=20 and width<=320,(t,clock,count,width)
    return count,width


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("--solo",action="store_true",help="test every live turn at each tick")
    args=parser.parse_args()
    check_carry()
    code=Path(__file__).with_name("manta.c").read_text()
    header=(args.out/"manta.h").read_text()
    model=array(header,"Vertex model")
    root=int(re.search(r"#define GEO_ROOT (\d+)",header).group(1))
    mesh=[[k//4 for k in row] for row in array(header,"Face shell")]
    assets=lighting(args.out,header)
    for name,length in (("cruise",1152),("climb",768)):
        keys=array(code,"Mark "+name)
        up=name=="climb"
        stats=[]
        for t in range(length):
            edge=max(0,min(t-12,(684 if up else 1056)-t)) if args.solo else 0
            # The tail enters the lift from below and skims the near
            # edge on a close pass in the city. A low bend should never
            # send it farther outside the frame than the original shot.
            idle=project(t,up,keys,model)
            lower=max(223,max(y for x,y in idle))
            for lever in range(-min(12,edge),min(20,edge)+1):
                points=project(t,up,keys,model,lever) if lever else idle
                assert all(0<=x<320 and 0<=y<=lower for x,y in points),(t,lever)
                hull=[]
                counts=measure(t,up,points,model,root,mesh,hull)
                load=[sprite_load(t,p,up,points,assets,hull) for p in range(max(t-3,0),t+5)]
                stats.append((*counts,*(max(v) for v in zip(*load))))
        peak=[max(v) for v in zip(*stats)]
        if args.solo:
            print(f"{name} tested {len(stats)} poses including live bends.")
        print(f"{name} passed all {length} ticks. Peaks of {peak[0]} tiles, {peak[1]} strokes,"
              f" {peak[2]} horizontal and {peak[3]} vertical pixels per face,"
              f" {peak[4]} sprites and {peak[5]} sprite pixels per line.")


if __name__=="__main__":
    main()
