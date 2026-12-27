"""Compare diagnostic 68000 sprite bytes to continuous ray/sphere roots.

python demo/build.py --only optics --sound -D OPT_CHECK_RAYS --out out/optics-check
python demo/optics/check.py out/optics-check
"""
import argparse
import math
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from capture import open_core,pad_button


def verify_rig(t,stick,p):
    """Derive both bearings from the sampled pad and the music clock."""
    gain=max(0,min(stick>>8,2*(t-8),2*(1096-t)))
    pitch=max(-gain,min(gain,((stick&255)^128)-128))
    turn=gain+2*pitch
    wave=lambda phase:round(256*math.sin(math.tau*phase/1024))
    j=t%384
    if t<384:
        a=512+8*t//3
        b=a+512+wave(4*t)//8
        a+=wave(8*t)//8
    elif t<768:
        a=512+4*j+wave(8*j)//8
        b=1024-4*j+wave(8*j)//8
    else:
        a=16*j//3+wave(16*j)//16
        b=a+512+wave(8*j)//8
    assert int(p[3])==(a+turn)%1024 and int(p[8])==(b-turn)%1024
    assert int(p[2])==(wave(3*t+2*turn)//32)&65535
    for k in (3,8):
        radius=round(108*math.sin(int(p[k+1])*math.pi/640))
        assert int(p[k+2])==radius
        assert int(p[k+3])==int(p[0])+radius*wave(int(p[k])+256)//256
        assert int(p[k+4])==int(p[1])+radius*wave(int(p[k]))//256
        if gain:
            assert 28<=int(p[k+4])<=196


class Sphere:
    def __init__(self,radius,blocks):
        y,x = np.mgrid[:blocks*32,:blocks*16]
        x,y = x*2+1-blocks*16, y+.5-blocks*16
        self.valid = (np.abs(x)+.5)**2+y*y <= radius**2
        d = np.sqrt(np.maximum(0,radius**2-x*x-y*y))
        self.origin = np.stack((x,y,d))
        self.v = 2*d*self.origin/(radius*radius)
        self.v[2] -= 1
        self.blocks = blocks
        self.radius = radius
        self.bytes = blocks**2 * 512

    def unpack(self,pixels):
        k = self.blocks
        return (pixels[:self.bytes].reshape(k,k,4,4,8,4)
                .transpose(0,3,4,1,2,5).reshape(k*32,k*16))

    def compare(self, pixels, marker, target, target_radius):
        # This calculation has no ring coordinates or angular recurrence.
        # Solve the full Cartesian quadratic at each primary sample.
        delta = target[:,None,None]-self.origin
        t = np.sum(self.v*delta,axis=0)
        dist2 = np.sum(delta**2,axis=0) - t*t
        expected = self.valid & (t>0) & (dist2 < target_radius**2)
        got = self.valid & ((pixels == marker)|(pixels == marker*16))
        # Hit point on the target, surface normal there, next reflected
        # ray and an entirely separate quadratic for the return.
        near=t-np.sqrt(np.maximum(0,target_radius**2-dist2))
        point=self.origin+near*self.v
        n=(point-target[:,None,None])/target_radius
        w=self.v-2*n*np.sum(self.v*n,axis=0)
        along=-np.sum(w*point,axis=0)
        miss=np.sum(point**2,axis=0)-along**2
        inside=expected&(along>0)&(miss<self.radius**2)
        back=got&(pixels>15)
        def stats(reference,observed):
            return [reference.sum(),observed.sum(),(reference&observed).sum(),
                    (reference|observed).sum(),np.count_nonzero(observed^reference)]
        return [stats(expected,got),stats(inside,back)]


def sprite_max(table):
    a = table[:67*4].reshape(67,4)
    assert np.array_equal(a[:,1]&127, np.arange(1,68)%67)
    top = (a[:,0]&511).astype(int)-128
    wide = (((a[:,1]>>10)&3)+1)*8
    high = (((a[:,1]>>8)&3)+1)*8
    y = np.arange(224)[:,None]-top
    live = (y>=0) & (y<high)
    return int(live.sum(1).max()), int((live*wide).sum(1).max())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--pal", action="store_true")
    p.add_argument("--core", default="genesis_plus_gx")
    p.add_argument("--solo",action="store_true",help="exercise live optical controls")
    args = p.parse_args()
    e = open_core(args.folder.resolve(),args.core,args.pal)
    ram = e._words
    moon, orb = Sphere(64,4),Sphere(28,2)
    at = lambda name:e.syms['optic_check_'+name]//2
    ptr = lambda name: int(ram[at(name)+1])//2
    seen = -1
    displayed = -1
    checks = []
    peaks = []
    try:
        controls=set()
        for field in range(1180):
            if args.solo:
                pad=(("B","Up"),("B",),("B","Down"),(),("B","Down"),("B","Up"),(),())
                e.hold([pad_button(args.core,k) for k in pad[(field//23)%8]])
            e.step()
            if e.get("fault") or e.get("errors"):
                raise ValueError("cartridge fault")
            if not e.get("on_screen"):
                if checks:
                    break
                continue
            show = e.get("shown")
            if show != displayed:
                displayed = show
                for j in range(3):
                    peaks.append(sprite_max(ram[ptr("picture")+j*716+448:]))
            now = e.get("optic_check_time")
            if now == seen:
                continue
            seen = now
            p = ram[at("pose"):at("pose")+13]
            stick=e.get("optic_check_stick") if "optic_check_stick" in e.syms else 0
            controls.add(stick)
            verify_rig(now,stick,p)
            for k, radius in ((0,64),(6,28),(11,28)):
                assert radius <= int(p[k]) <= 320-radius
            i = ptr("buffer")
            data = ram[i:i+6144].astype(">u2").view(np.uint8)
            large = moon.unpack(data)
            frame = []
            for j in range(2):
                phi,theta = p[3+j*5:5+j*5].astype(float)*np.pi/[512,640]
                target = np.array([np.sin(theta)*np.cos(phi), np.sin(theta)*np.sin(phi),
                                   np.cos(theta)]) * 108
                small = orb.unpack(data[8192+j*2048:])
                frame += [moon.compare(large, j+1, target, 28),
                          orb.compare(small,3,-target,64)]
            checks.append(frame)
        assert e.get("missed")==0
    finally:
        e.quit()
        e.session.cleanup()
    print(f"{len(checks)} optical updates, last score tick {seen}.")
    assert len(checks)>300 and seen>=1100
    for k in (0,1):
        print(("Second surface","Third surface")[k])
        for title, row in zip(("moon to hot", "hot to moon", "moon to cold", "cold to moon"),
                              np.sum(checks,axis=0)[:,k]):
            expected, measured, intersection, union, different = row
            print(f"{title:15} {measured:7} hits, {expected:7} reference, "
                  f"{different:6} disagreements, {intersection/union:7.3%} IoU")
            assert intersection/union > (.90,.78)[k]
    n,dots = np.max(peaks,axis=0)
    print(f"Peak sprites {n} per line and {dots} dots")
    if args.solo:
        assert {0,0x2000,0x2020,0x20e0}<=controls
        print(f"Checked {len(controls)} live control states.")
    assert n<=20 and dots<=320


if __name__=="__main__":
    main()
