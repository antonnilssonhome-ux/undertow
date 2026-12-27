"""Compile the polar screen projection. No animation frames are stored."""
from art import *

W=160
N=64

def rays():
    x,y=np.meshgrid(np.arange(W),np.arange(56))
    x=x+.5
    y=2*y+1.
    r=np.hypot(x,y)
    # One angular period in a quadrant. Inverse radius gives ray depth.
    u=np.arctan2(y,x)*(128/np.pi)
    v=6700/(r+13)
    # Each word samples a pair of neighbouring screen points. Classify
    # their first UV difference for a second radiance lookup at no extra
    # cost during playback.
    x0=np.rint(u[:,::4]).astype(int)
    z0=np.rint(v[:,::4]).astype(int)
    du=np.rint(u[:,2::4]).astype(int)-x0
    dz=np.rint(v[:,2::4]).astype(int)-z0
    d=np.stack([du,dz],axis=-1).reshape(-1,2)
    delta=np.array([[0,0],[-1,0],[0,-1],[-1,-1],[-2,-3],[-1,-6]])
    for it in range(12):
        ids=np.argmin(((d[:,None]-delta[None])**2).sum(-1),axis=1)
        for k in range(len(delta)):
            delta[k]=np.rint(d[ids==k].mean(0))
    print("Pair deltas",delta.tolist())
    # MOVE.W d16(a1..a6),(a0)+. The 68000 is already walking a texture,
    # so the machine code doubles as the UV map. In tile column order.
    opcode=(0x30e9+ids.reshape(56,40))
    disp=((z0%64)*64+(x0%64))*2
    kernel=words(np.stack((opcode,disp),axis=2).reshape(7,8,20,2,2).swapaxes(1,2))
    assert len(kernel)==2240*4
    return kernel,delta


def colour(u,v):
    a=u*np.pi/32
    b=v*np.pi/32
    t=b+a+.7*np.sin(b*2)+.32*np.sin(a*3-b)
    return ((1.2+1.24*np.cos(t)+.54*np.cos(t*2+.8)+
             .45*np.sin(a*4-b*3)+.29*np.cos(t*7+b)).round().clip(0,3)).astype(int)


def texture(delta):
    v,u=np.mgrid[:128,:64]
    a=colour(u,v)
    b=colour(-u,v)
    out=bytearray()
    for du,dv in delta:
        x=colour(u+du,v+dv)
        y=colour(-u-du,v+dv)
        out+=words((a*4+b)*0x1100+(x*4+y)*0x11)
    assert len(out)==98304
    return bytes(out)


def glass():
    # Draw an independent 1-pixel-wide cage of translucent glass. Near
    # the eye it becomes the black transition to the abyss. The two
    # light bands have independent cycling periods and coefficients.
    y,x=np.mgrid[0:256,0:512]
    x=(x+96)%512-96-159.5
    y=((y+72)%256-72-55.5)*2
    r=np.hypot(x,y)
    a=np.arctan2(y,x)
    hot=4*a+np.log(r)*5.5+.23*np.sin(10*a+r*.073)
    caustic=np.sin(hot)+.21*np.cos(5*hot+r*.27)
    mask=(np.abs(caustic)<.074)|((abs(np.sin(hot+.2))<.17)&(caustic<0))
    mask&=(r<225)
    shine=r*.22+np.sin(2*a)*2-r*.11*np.sin(a*6)+a*(30/np.pi)
    pixels=np.where(mask,1+np.floor(shine).astype(int)%15,0)
    core=tiles(r).min(1)<28
    core_r=untile(np.broadcast_to(core[:,None],(len(core),64)),512)
    spiral=3*a+np.log(r)*9
    image=np.where(r<15,1,2+np.floor(spiral*(14/(2*np.pi))).astype(int)%14)
    f=np.where(core,0xc000,0xe000)
    p=np.where(core_r,np.where(r<28+2*np.sin(spiral),image,0),pixels)
    end=plate("shell",np.zeros((4,16)),tiles(p),f,512,base=141)
    assert end<1500


def palettes():
    def line(s):
        codes=np.array(colors(s))
        return (codes[:,None]>>np.array([1,5,9]))&7
    cold=line("000 001 103 215 014 025 226 426 057 267 547 646 477 677 776 777")
    pink=line("000 101 102 215 203 315 225 256 614 735 625 577 756 777 776 777")
    gold=line("000 001 113 225 202 313 424 537 622 733 744 777 754 764 776 777")
    ink=line("000 001 102 214 013 124 126 237 036 246 557 647 376 477 577 777")
    pulse=line("001 012 024 036 167 377 777 777 674 745 513 302 103 002 001")
    iris=line("001 001 002 013 015 126 237 457 625 415 305 114 103 102")
    out=[]
    for i in range(64):
        a,b=((cold,ink),(ink,pink),(pink,gold),(gold,cold))[i//16]
        p=np.rint(a+(b-a)*((i%16)/16)).clip(0,7)
        out+=list(p)+list(p.reshape(4,4,3).swapaxes(0,1).reshape(16,3))
    shifts=[]
    for i in range(15):
        shifts+=list(np.vstack([[[0,0,0],[0,0,1]],np.roll(iris,i,axis=0),
                                  [[0,0,0]],np.roll(pulse,-i,axis=0)]))
    for i in range(17):
        out+=list(np.rint(cold*(i/16)))+list(np.rint(cold*(i/16)).reshape(4,4,3).swapaxes(0,1).reshape(16,3))
    return words(np.vstack([out,shifts])@[2,32,512])


def map_():
    h,w=np.mgrid[0:32,0:64]
    w=np.where(w>=52,w-64,w)
    h=np.where(h>=24,h-32,h)
    dx=np.abs(w-19.5)-.5
    dy=np.abs(h-6.5)-.5
    fx=np.where(dx<20,w<20,w>=20)
    fy=np.where(dy<7,h<7,h>=7)
    dx=np.where(dx>=20,39-dx,dx).astype(int).clip(0,19)
    dy=np.where(dy>=7,13-dy,dy).astype(int).clip(0,6)
    tile=1+dx+20*dy
    flags=(fx.astype(int)<<11)|(fy.astype(int)<<12)|((fx!=fy).astype(int)<<13)
    return words(flags|tile)


def current():
    # One spatial curve shared across the run, with the second surface
    # displacing a few pixels in front of the current in deeper water.
    y=np.arange(1024+224)*(np.pi/512)
    b=19*np.cos(y*2)+11*np.sin(y*4)+2*np.sin(12*y)
    a=b+2.8*np.cos(8*y)
    return words(np.rint([a,b]).T)


def streaks():
    # A trail has 16 azimuths. A 180 degree turn costs two flip bits.
    y,x=np.mgrid[-8:8,-8:8]+.5
    data=bytearray()
    for level in range(4):
        for i in range(16):
            c,s=np.cos(np.pi*i/16),np.sin(np.pi*i/16)
            along=x*c+y*s
            across=x*s-y*c
            head=1+level*.9
            n=head-along
            z=n/(2.2+level*3)
            mask=(z>=0)&(z<1)&(abs(across)<(.7+level*.36)*np.maximum(0,1-z)**.6)
            pic=np.where(mask,np.where(z<.24,15,np.where(z<.48,12,np.where(z<.74,9,5))),0)
            data+=pack(tiles(pic).reshape(2,2,64).swapaxes(0,1))
    return data


if __name__=="__main__":
    kernel,delta=rays()
    ensure(ASSET/"polar.68k",kernel)
    glass()
    ensure(ASSET/"whirl.bin",map_()+texture(delta)+palettes()+current()+streaks())
