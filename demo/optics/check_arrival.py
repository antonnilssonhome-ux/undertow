"""Verify the potential field and the arriving mirrors in production VRAM.

python -B demo/build.py --pair bloom --sound --out out/arrival-test
python -B demo/optics/check_arrival.py out/arrival-test
python -B demo/optics/check_arrival.py out/arrival-test --pal
"""
import argparse
import math
from pathlib import Path
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"demo"))
from capture import open_core
from check_sat import VDP, check_frame, walk


class Potential:
    def __init__(self,folder):
        names={r[2]:int(r[0],16) for line in (folder/"symbol.txt").read_text().splitlines()
               if len(r:=line.split())==3}
        start=names["music_pulse"]+3840
        self.pulse=(folder/"Undertow.md").read_bytes()[start:start+768]
        # These are the original tiles, before any changes to their order.
        raw=(ROOT/"demo"/"assets"/"bloom.bin").read_bytes()
        def part(*shape):
            nonlocal raw
            a=np.frombuffer(raw,">u2",count=math.prod(shape)).reshape(shape)
            raw=raw[a.nbytes:]
            return a
        part(64)
        self.kernel=part(8,8,10,12)
        self.top=part(32768)
        self.bottom=part(32768)
        self.patch=part(16384)
        self.tiles=part(1056,16)
        part(64,48)
        self.stars=part(64,16)
        assert part(1)[0]==378*32
        self.map=part(64,64)
        self.shift=part(1248,2)
        part(2,22)
        self.back=part(378,16)
        assert len(raw)==0

    @staticmethod
    def compare(real,pattern,ref,original,base):
        # Names can change. Colours, flip bits and actual pixels must agree.
        cur=real&2047
        old=ref&2047
        assert np.array_equal(real&0xf800,ref&0xf800)
        assert np.array_equal(cur==0,old==0)
        used=old!=0
        assert np.array_equal(pattern[cur[used]],original[old[used]-base])

    def lights(self,t):
        wave=lambda k:round(math.sin(k*math.tau/256)*256)
        if t<384:
            hit=self.pulse[t]>>4
            age=min(208,max(0,t-80))
            spread=min(t//2,36)+age//4
            height=9+age//4
            spin=(-3*t)%1024
            centre=int(self.shift[spin+62,1])-416
            if t>320: centre=centre*(384-t)//64
            for i in range(min(7,1+t//8)):
                a=t+37*i
                radius=spread+wave(3*a+t)//32+hit//2
                x=160+centre+(0 if t<8 else wave(a+64)*radius//256)
                y=64+age//4+wave(t*3)//32+wave(a)*height//256
                yield x,y
            return
        for i in range(7):
            a=t+i*37
            u=160+wave(a*2+64)*82//256+wave(2*t+11*i)*18//256
            v=112+wave(a*3)*(51+(self.pulse[t]>>5))//256
            if t<448:
                x=160+wave(a+64)*88//256
                y=112+wave(a)*61//256
                blend=t-384
            elif t<640:
                yield u,v
                continue
            else:
                a=t+148+51*(i-4)
                x=(56,271)[i] if i<2 else 164+wave(a+64)*31//256
                y=107 if i<2 else 107+wave(a)*31//256
                blend=max(0,704-t)
            yield x+(u-x)*blend//64,y+(v-y)*blend//64

    def check(self,m,t,sprites):
        field=np.zeros((30,40),np.uint16)
        wave=lambda k:round(math.sin(k*math.tau/256)*256)
        bank=705 if t>=704 else 1360
        glints=[]
        for u,v in self.lights(t):
            x=min(271,max(40,u))
            y=min(183,max(40,v))
            phase=(t//8 if t<384 else t//6)+len(glints)
            glints.append((x-16,y-16,32,32,0xe000+bank+16*(phase%4)))
            j=(y>>3)-4
            k=(x>>3)-5
            field[j:j+10,k:k+12]+=self.kernel[y&7,x&7]
        index=((field//2)+16384)&32767
        code=(self.top[index[:28]]+self.bottom[index[1:29]])//2
        labels=self.patch[code]
        actual=m[0x6000:0x6800].reshape(32,64)[:28,:40]
        pattern=m.reshape(-1,16)
        self.compare(actual,pattern,labels,self.tiles,1)
        assert not pattern[0].any()

        # A vertical pan carries the grid up behind the seven lights.
        if t<240: first=14+wave(t)//32
        elif t<384: first=10-(t-240)*7//4
        else: first=272+wave(t*2)//16+max(0,t-736)//2
        rows=(np.arange(224)+first)//8%64
        grid=m[0x7000:].reshape(64,64)
        self.compare(grid[rows],pattern,self.map[rows],self.back,1057)
        roll=(-t*3)&1023
        assert np.array_equal(m[0x6a00:0x6bc0].reshape(224,2),self.shift[roll:roll+224])
        assert np.array_equal(pattern[bank:bank+64],self.stars)
        expected=glints if t<754 else glints[:2] if t<760 else []
        assert [(s.x,s.y,s.w,s.h,s.tile) for s in sprites if (s.tile&2047)>=705]==expected


def reveal(t,sprites):
    seen=[np.zeros((n,n),bool) for n in (16,8,8)]
    for s in sprites:
        tile=s.tile&2047
        if tile>=705:
            assert 705<=tile<769 and s.w==s.h==32
            continue
        k=0 if tile<=256 else 1 if tile<=320 else 2
        assert s.tile>>11==(0x18,0x10,0x14)[k]
        n=len(seen[k])
        oldx=s.x-(100,24,240)[k]
        oldy=s.y-(43,75,75)[k]
        assert (oldx|oldy)&7==0
        x,y=oldx//8,oldy//8
        for dx in range(s.w//8):
            for dy in range(s.h//8):
                u,v=x+dx,y+dy
                assert 0<=u<n and 0<=v<n and not seen[k][v,u]
                seen[k][v,u]=True
                block=(v//4)*(n//4)+(u//4)
                expected=(1,257,321)[k]+16*block+4*(u%4)+v%4
                assert tile==expected,(t,s,tile,expected)
                tile+=1
    # Independent tile-centre test for the three circles. Each aperture
    # becomes a full square of sprites once its outer edge reaches the rim.
    for k,r in enumerate(((t-744)/2,t-759,t-761)):
        n=len(seen[k])
        y,x=np.mgrid[:n,:n]+.5-n/2
        expected=(x*x+y*y<max(0,r)**2)|(r>=n//2)
        assert np.array_equal(seen[k],expected),(t,k)
    return sum(int(a.sum()) for a in seen)


def opening(m,sprites,reg,age):
    assert reg[2]==0x30 and reg[4]==7 and reg[5]==0x78 and reg[13]==0x3d
    assert len(sprites)==67
    page=min(s.tile&2047 for s in sprites[3:27])
    assert page in (1,385) and (age or page==1)
    assert sorted(s.tile&2047 for s in sprites[3:27])==list(range(page,page+384,16))
    # Compute the names the VDP will fetch, including partial tiles across
    # a scroll wrap. At the cut only part of the skyline is in residence.
    a=m[0x6000:0x6800].reshape(32,64)
    b=m[0x7000:0x7800].reshape(32,64)
    scroll=m[0x7a00:0x7bc0].reshape(224,2)
    y,x=np.mgrid[:224,:320]
    visible=np.stack((a[y//8,((x-scroll[:,0,None])%512)//8],
                      b[y//8,((x-scroll[:,1,None])%512)//8]))
    limit=1451 if age<2 else 1483
    assert (visible&2047).max()<limit
    end=0x7f00 if not age else 0x8000
    for s in sprites:
        assert (s.tile&2047)+s.w*s.h//64<=end//16
    return (m[16*page:16*page+6144].copy(),m[769*16:limit*16].copy(),visible,
            m[0x7800:0x790c].copy(),scroll.copy(),m[0x7c00:end].copy())


def inspect(folder,pal):
    model=Potential(folder)
    e=open_core(folder,"picodrive",pal)
    state=VDP(e)
    peak=[]
    fields=total=0
    first=None
    natural=[]
    seek=False
    restarted=False
    cold=0
    try:
        for i in range(12500):
            e.step()
            e.hold([])
            assert not e.get("errors") and not e.get("fault") and not e.get("missed")
            if not e.get("on_screen"):
                if seek: restarted=True
                continue
            t=e.get("shown")
            entry=e.get("entry_time")
            if entry==4608 and fields:
                if seek and not restarted: continue
            elif entry!=3840: continue
            reg,vram,mirror=state.read()
            summary=check_frame(reg,vram,mirror)
            assert not any(summary[k] for k in ("error","excess","lost","changed"))
            start=(reg[5]&126)<<9
            sprites,error=walk(vram[start:start+640],mirror)
            assert not error
            m=np.frombuffer(vram,"<u2")
            if entry==4608:
                data=opening(m,sprites,reg,cold if restarted else len(natural))
                if not restarted:
                    if not natural:
                        assert t==0 and np.array_equal(data[0],first)
                    natural.append(data)
                    if len(natural)==7:
                        e.hold(["Start"])
                        seek=True
                    continue
                for a,b in zip(natural[cold],data):
                    assert np.array_equal(a,b),(cold,t,np.flatnonzero(a!=b)[:5])
                cold+=1
                if cold<len(natural): continue
                break
            fields+=1
            peak.append([summary[k] for k in ("links","sprites","dots")])
            try:
                model.check(m,t,sprites)
            except AssertionError as err:
                raise AssertionError(f"Bloom mismatch at local tick {t}") from err
            if t>=744:
                if first is None: first=m[16:16+6144].copy()
                assert np.array_equal(first,m[16:16+6144])
                total+=reveal(t,sprites)
        else:
            raise RuntimeError("Missing linked Bloom to Optics or chapter restart")
    finally:
        e.quit()
        e.session.cleanup()
    assert cold==7 and (fields,total)==((640,2844) if pal else (768,3600))
    print(f"{fields} fields, {total:,} projected tiles and {cold} matching cold start pictures.")
    links,slots,dots=np.max(peak,axis=0)
    print(f"Peak chain {links}, peak row {slots} sprites and {dots} dots")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--pal",action="store_true")
    opt=parser.parse_args()
    inspect(opt.folder.resolve(),opt.pal)
