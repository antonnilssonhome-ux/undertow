"""Original rotating sea, a solar clock, and the sky above Ascent."""
import argparse
import math
from pathlib import Path
import sys

import numpy as np
import photosphere

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"geometry"))
import ascent
from environment import pattern_bytes


def save(path,data):
    if isinstance(data,str):
        data=data.encode("ascii")
    if not path.exists() or path.read_bytes()!=data:
        path.write_bytes(data)


class Table:
    def __init__(self):
        self.payload=bytearray()
        self.symbols=[]

    def put(self,name,values,ctype="u16"):
        t={"s16":">i2","u16":">u2","u8":"u1"}[ctype]
        data=np.asarray(values).astype(t)
        assert not len(self.payload)&1
        self.symbols.append((name,len(self.payload),data.size,ctype))
        self.payload+=data.tobytes()

    def raw(self,name,blob):
        self.put(name,np.frombuffer(blob,np.uint8),"u8")

    def save(self,out):
        save(out/"daybreak.bin",self.payload)
        inc=['    .section .rodata', '    .align 2', 'daybreak_data:',
             '    .incbin "daybreak.bin"']
        header=[]
        for name,pos,size,ctype in self.symbols:
            inc.extend((f"    .globl {name}", f"    .set {name},daybreak_data+{pos}"))
            header.append(f"extern const {ctype} {name}[{size}];")
        save(out/"daybreak.inc","\n".join(inc)+"\n")
        save(out/"daybreak_table.h","\n".join(header)+"\n")


def sun_dial():
    """Seamless cloud banks with a bright brass armillary above them."""
    rng=np.random.default_rng(1287)
    y,x=np.mgrid[-128:128,-128:128]
    r=np.hypot(x,y)
    a=np.arctan2(y,x)
    cloud=np.zeros_like(r)
    for wavelength,force in ((4,.72),(8,.54),(13,.33),(24,.16),(48,.08)):
        for _ in range(6):
            u,v=rng.integers(1,wavelength+1,size=2)
            if rng.random()<.5:
                v=-v
            cloud+=force*np.cos(math.tau*(u*x+v*y)/256+rng.random()*math.tau)
    sea=np.clip(cloud*.9+4.9,1,8)
    ridge=np.maximum(cloud-np.roll(cloud,1,axis=0),0)
    sea=np.clip(sea+ridge*1.6,0,9)
    # Sun petals on dark enamel and a pair of enclosing brass rings.
    # Soft edges keep the distant ornament from turning to white noise.
    blades=.5+.5*np.cos(6*a-r*.14)
    dial=1.5+11*blades**2*np.clip((50-r)/12,0,1)
    edge=np.clip((61-r)/6,0,1)
    sea=sea*(1-edge)+dial*edge
    sea+=10*np.exp(-((r-53)/4)**2)
    sea+=4*np.exp(-((r-68)/3)**2)
    sea+=12*np.exp(-(r/11)**2)
    for i in range(6):
        t=i*math.tau/6
        dist=np.hypot(x-75*math.cos(t),y-75*math.sin(t))
        sea+=9*np.exp(-(dist/6)**2)
    return np.clip(np.rint(sea),1,15).astype(np.uint8)


def strips():
    """A four-row shift complements the two planes' coverage masks."""
    ink=[]
    x=np.arange(8)
    cover=np.array([[0,0,0,0,0,0,0,0],[0,1,1,0,0,0,0,0],
                    [0,0,0,1,1,1,1,0],[1,1,1,1,0,0,1,1]],bool)
    cover=np.concatenate((cover,~cover))
    for a in range(16):
        for b in range(16):
            phase=np.clip((x-1.5)/4,0,1)
            value=np.clip(np.rint((1-phase)*a+phase*b),1,15)
            ink.append(np.where(cover,value,0))
    return pattern_bytes(np.asarray(ink,np.uint8))


def sky(t):
    """The lower 17 rows also serve as the horizon in Ascent."""
    bitmap,names,rng=ascent.shared_sky()
    t.raw("day_cloud",pattern_bytes(bitmap))
    t.put("day_sky",names)
    # launch.c retains all live source patterns in the destination
    # range while compacting the top 32 rows into the lettering bank.
    live=set((names[:34,12:55]&2047).ravel())
    top=set((names[:32,12:55]&2047).ravel())
    assert 512<=min(top) and max(top)<512+len(bitmap)
    assert len(top | (live & set(range(847,1036))))<=1036-847
    stars=np.zeros((48,64),int)
    for _ in range(64):
        stars[rng.integers(0,26),rng.integers(0,64)]=0xc000+rng.integers(170,174)
    stars[38:]=0x4000+247
    t.put("day_stars",stars)
    # Ascent's last scanline offsets are -22 over the sky and -40 on
    # the water. Fold the latter into a five-tile shift of its old map.
    water,sea=ascent.surface()
    t.raw("day_tide",water)
    t.put("day_lap",np.roll(sea,-17,axis=1)|0xa000)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    t=Table()
    sea=np.roll(sun_dial(),128,axis=0)
    t.put("day_hi",sea<<4,"u8")
    t.put("day_lo",sea,"u8")
    t.raw("day_strips",strips())
    t.raw("day_sprites",pattern_bytes(photosphere.sprites()))
    t.put("day_ripples",photosphere.moon_path())
    t.raw("day_eclipse",pattern_bytes(photosphere.eclipse()))
    t.raw("day_corona",pattern_bytes(photosphere.corona()))
    sky(t)
    turn=np.sin(np.arange(1024)*math.tau/1024)
    t.put("day_turn",np.rint(turn*32767),"s16")
    t.put("day_roll",np.rint(np.tile(turn[::4],2)*6),"s16")
    height=np.arange(16,144)[:,None]/2
    depth=40+4*np.arange(28)[None,:]
    t.put("day_focus",np.rint(2048*height/depth),"s16")
    t.put("day_palette",photosphere.grades(ascent.DAWN,ascent.CLOUD))
    t.save(a.out)


if __name__=="__main__":
    main()
