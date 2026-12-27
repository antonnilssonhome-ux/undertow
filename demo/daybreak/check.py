"""Verify the interleaved plane renderer in a running diagnostic ROM.

python demo/build.py --only daybreak --sound -D DAYBREAK_CHECK --out out/daybreak-check
python demo/daybreak/check.py out/daybreak-check
"""
import argparse
import math
from pathlib import Path
import re
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from capture import open_core, pad_script


def resources(folder):
    data=(folder/"daybreak.bin").read_bytes()
    offsets=dict(re.findall(r"day_(\w+),daybreak_data\+(\d+)",
                            (folder/"daybreak.inc").read_text()))
    def pixels(name,count):
        blob=np.frombuffer(data,"u1",count*32,int(offsets[name]))
        return np.stack((blob>>4,blob&15),1).reshape(count,8,8)
    sea=np.frombuffer(data,"u1",65536,int(offsets["lo"])).reshape(256,256)
    hi=np.frombuffer(data,"u1",65536,int(offsets["hi"])).reshape(256,256)
    assert np.array_equal(hi,sea<<4)
    # Neither a colour sample nor a transparent hole may be doubled by
    # the four-pixel shift, even when the two tile IDs disagree.
    mask=pixels("strips",256)>0
    assert np.all(mask==mask[0])
    assert np.all(mask^np.roll(mask,4,axis=1))
    cloud=pixels("cloud",896)
    names=np.frombuffer(data,">u2",48*64,int(offsets["sky"]))
    pic=cloud[(names&2047)-512].copy()
    for f in (1,2,3):
        sel=(names>>11&3)==f
        pic[sel]=pic[sel,::-1 if f&2 else 1,::-1 if f&1 else 1]
    pane=pic.reshape(48,64,8,8).transpose(0,2,1,3).reshape(384,512)
    y,x=np.mgrid[:384,:512]
    disc=np.hypot(x-251,y-340)<33
    missed=np.count_nonzero(disc^(pane==0))
    print(f"Solar aperture differs from the ideal circle at {missed} pixels.")
    assert missed<=32
    return np.roll(sea,128,axis=0)


def project(sea,frame,pose,t):
    r,lateral,height,pitch=pose[:4]
    n=max(0,(115-pitch)//4)
    if not n:
        return 0,0.,0.
    # Reconstruct the camera from the control points. Take every sample
    # directly at its row and column, independent of the 68000 carry chain.
    sine=round(256*math.sin(math.tau*(t//2)/256))
    angle=(t*3+sine//4)*math.tau/1024
    c=round(math.cos(angle)*32767)
    s=round(math.sin(angle)*32767)
    u0=32768+(s*r+c*lateral)//128
    v0=32768-(c*r-s*lateral)//128
    row=np.arange(n)[:,None]
    col=np.arange(80)[None,:]-40
    scale=(8+height/2)*4/(40+4*row)
    step=np.rint(scale*512).astype(int)
    du,dv=(step*c+32768)//65536,(step*s+32768)//65536
    u=(u0+col*du-40*dv)/256
    v=(v0+col*dv+40*du)/256
    expected=sea[np.floor(v).astype(int)%256,np.floor(u).astype(int)%256]
    expected=expected[:,::2].astype(int)*16+expected[:,1::2]
    expected|=np.where(row<4,0xa100,0x8100)
    output=(frame[:1792].reshape(2,14,64).transpose(1,0,2)
            .reshape(28,64)[:n,:40])
    if not np.array_equal(expected,output):
        failures=np.argwhere(expected!=output)
        i,j=failures[0]
        raise ValueError(f"{t}: {len(failures)} tile mismatches. "
                         f"First at row {i}, col {j}. "
                         f"Expected {expected[i,j]:04x}, got {output[i,j]:04x}")

    # Compare pre-sampling coordinates with the exact continuous camera.
    cc,ss=math.cos(angle),math.sin(angle)
    uf=128+ss*r+cc*lateral+scale*(col*cc-40*ss)
    vf=128-cc*r+ss*lateral+scale*(col*ss+40*cc)
    error=(uf-u)**2+(vf-v)**2
    return error.size,error.sum(),error.max()


def check_wake(sat,history):
    """Reconstruct both tip positions from the actual wing frames."""
    wake=sat[34:40].astype(int)
    if wake[0,2]!=0x80fa:
        history.clear()
        assert np.all((wake[:,2]>=0x80aa)&(wake[:,2]<=0x80ad))
        assert not (wake[:,1]&0xf00).any()
        return 0
    wing=sat[1:3].astype(int)
    tip_x=wing[:,3]-128+[0,31]
    tip_y=wing[:,0]-128+4+2*(((wing[:,2]&2047)-1)//12)
    history.append((tip_x,tip_y))
    for k in range(3):
        pair=wake[2*k:2*k+2]
        if len(history)<=3*k:
            assert np.all((pair[:,2]>=0x80aa)&(pair[:,2]<=0x80ad))
            continue
        x,y=history[-1-3*k]
        patterns=[0x80fa-k]*2 if k else [0x80fa,0x88fa]
        assert np.array_equal(pair[:,2],patterns)
        size=8 if k else 16
        assert np.all((pair[:,1]&0xf00)==(0 if k else 0x500))
        assert np.array_equal(pair[:,3]-128,x-([4,11] if not k else 3))
        assert np.array_equal(pair[:,0]-128,y+(k*8-3 if k else -7))
        assert np.all((pair[:,3]>=128)&(pair[:,3]+size<=448))
        assert np.all((pair[:,0]>=128)&(pair[:,0]+size<=352))
    return 1


def display(frame,pose,t,history):
    shift=pose[3]
    assert (frame[1792:1794]==[272-shift,268-shift]).all()
    assert (frame[1794:1822].view(np.int16)==pose[4]-251).all()
    def roll(x):
        return round(6*math.sin(math.tau*x/256))
    live=max(0,(t+1)//2-4)
    tide=[0 if i<=live or i>=12 else (roll(t*9+i*17)-roll(i*17))//2 for i in range(28)]
    assert (frame[1822:1850].view(np.int16)==tide).all()
    assert not frame[1878:1906].any()
    sat=frame[1906:1906+62*4].reshape(62,4)
    assert np.array_equal(sat[:,1]&127,np.arange(1,63)%62)
    w=((sat[:,1]>>10&3)+1)*8
    h=((sat[:,1]>>8&3)+1)*8
    top=(sat[:,0]&511).astype(int)-128
    y=np.arange(224)[:,None]-top
    active=(y>=0)&(y<h)
    assert not (active&((sat[:,3]&511)==0)).any()
    if 32<=t<=672:
        left=(sat[:5,3]&511).astype(int)-128
        assert np.all((left>=0)&(left+w[:5]<=320))
        assert np.all((top[:5]>=0)&(top[:5]+h[:5]<=112+shift))
    return int(active.sum(1).max()),int((active*w).sum(1).max()),check_wake(sat,history)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--core",default="genesis_plus_gx")
    parser.add_argument("--pal",action="store_true")
    parser.add_argument("--pad",default="",help="buttons by physical frame as in capture.py")
    a=parser.parse_args()
    sea=resources(a.folder)
    e=open_core(a.folder.resolve(),a.core,a.pal)
    controls=pad_script(a.core,a.pad)
    counts=[]
    checks=[]
    shown=[]
    history=[]
    try:
        for _ in range(820):
            e.hold(controls.get(e.get("presents"),[]))
            e.step()
            assert not e.get("fault") and not e.get("errors")
            if not e.get("on_screen"):
                if shown:
                    break
                continue
            assert e.get("submit_ticks")==1
            # The CPU may already have finished tomorrow's picture when
            # a core returns. Use the buffer actually sent by the VBlank.
            now=e.get("shown")
            if shown and shown[-1]==now:
                continue
            shown.append(now)
            size=1906+62*4
            slot=(e.get("presents")-1)&1
            f=e.syms["work"]//2+slot*(size+10)
            frame=e._words[f:f+size]
            pose=e._words[f+size:f+size+8].view(np.int16).astype(int)
            assert int(e._words[f+size+8])==now
            phase=max(0,min(16,(now-352)//2,(482-now)//2))
            assert int(e._words[f+size+9])==phase
            checks.append(project(sea,frame,pose,now))
            counts.append(display(frame,pose,now,history))
        assert e.get("missed")==0
    finally:
        e.quit()
        e.session.cleanup()
    total,err,peak=map(np.asarray,zip(*checks))
    n,dots,_=np.max(counts,axis=0)
    traced=sum(row[2] for row in counts)
    print(f"{len(shown)} views to local tick {shown[-1]}, {total.sum():,} texels match.")
    print(f"Coordinate error RMS {math.sqrt(err.sum()/total.sum()):.4f}, "
          f"peak {math.sqrt(peak.max()):.4f} texels.")
    print(f"Peak sprites {n} per line and {dots} dots")
    if traced:
        print(f"Matched the wingtip trail history on {traced} views.")
    assert len(shown)>620 and shown[-1]>750 and n<=20 and dots<=320
    assert np.diff(shown).max()<=(2 if a.pal else 1)


if __name__=="__main__":
    main()
