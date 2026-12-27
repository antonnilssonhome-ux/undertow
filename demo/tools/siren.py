"""Spectral portrait. A single moving ink has three simultaneous intensities."""
from art import *

W,H=336,240


def reserve(p,idx,f):
    """Free one DAC word by measuring the cost of merging two entries."""
    freq=np.array([np.bincount(idx[f==i<<13].flatten(),minlength=16) for i in range(4)])
    rgb=(p[...,None]>>np.array([1,5,9]))&7
    d=(LEVEL[rgb[:,:,None]]-LEVEL[rgb[:,None]])*WEIGHT
    e=(d*d).sum(-1)*freq[...,None]
    e[:,np.arange(16),np.arange(16)]=np.inf
    e[:,0,:]=e[:,:,0]=np.inf
    bank,out,alt=np.unravel_index(e.argmin(),e.shape)
    idx[(f==bank<<13)[:,None]&(idx==out)]=alt
    p[bank,[15,out]]=p[bank,[out,15]]
    idx[(f==bank<<13)[:,None]&(idx==15)]=out
    p[[0,bank]]=p[[bank,0]]
    p[0,15]=0
    f[:]=np.where(f==0,bank<<13,np.where(f==bank<<13,0,f))
    assert not (idx[f==0]==15).any()


def spectrum():
    # Match the target caustic to 256 different DAC words. Keep the
    # sequence closed so it can circulate without a seam.
    from scipy.optimize import linear_sum_assignment
    t=np.arange(256)*(np.pi/128)
    curve=np.stack([3.5+3.3*np.cos(t)+.9*np.cos(t*7),
                    3.5+3*np.sin(t)+1.2*np.sin(t*5),
                    5.6+1.5*np.cos(t*3+.4)],axis=1)
    def cost(target):
        return (((target[:,None]-DAC[None])*WEIGHT)**2).sum(2)
    d=cost(curve)
    penalty=np.minimum(0,DAC[:,2]-3)**2*2
    _,seq=linear_sum_assignment(d+penalty)
    # Perform local reversals to reduce jumps while retaining the form
    # of the hue trajectory. Every point remains distinct.
    jump=np.sqrt(DIST)
    rng=np.random.default_rng(42)
    for _ in range(6):
        for i in rng.permutation(256):
            for n in range(2,13):
                k=(np.arange(n)+i)%256
                a,b=seq[i-1],seq[(i+n)%256]
                l,r=seq[k[0]],seq[k[-1]]
                step=jump[a,l]+jump[r,b]-jump[a,r]-jump[l,b]
                if step>1.3*(d[k,seq[k[::-1]]]-d[k,seq[k]]).sum()+.01:
                    seq[k]=seq[k[::-1]]
    assert len(set(seq))==256
    return words(np.tile(WORD[seq],2))


def braid(glint):
    # Three lobes of a spun glass filament, traced in texture space.
    # Their mask will travel in the sprite layer, behind the bubbles.
    y,x=np.mgrid[:256,:48]
    angle=y*(np.pi/128)
    depth=np.full(x.shape,-10.)
    a=np.zeros(x.shape,np.uint8)
    m=np.zeros_like(a)
    for j in range(3):
        q=angle*2+j*2*np.pi/3+.26*np.sin(angle*3)
        z=np.cos(q)
        center=23.5+np.sin(q)*16
        width=4+z*.87+np.cos(angle*5+j)*.95
        u=(x-center)/width
        enable=(abs(u)<1)&(z>depth)
        edge=enable&(u<-.8)&(z>.15)
        depth[enable]=z[enable]
        a[enable]=15
        a[edge]=glint
        lit=(u+.08*np.sin(q*7))
        m[enable]=np.where(lit<-.15,14,np.where(lit>.46,15,0))[enable]
        m[edge]=0
    plane=np.zeros((256,512),np.uint8)
    plane[:,8:56]=a
    plane[:,280:328]=np.roll(a[:,::-1],-64,axis=0)
    mask=tiles(m).reshape(8,4,6,64).swapaxes(1,2)
    return plane,pack(mask[:,:4])+pack(mask[:,4:])


def pose(pic,pal,ids,banks,closed=0,gaze=0):
    """A 72 x 32 eye cel. Interpolate the lid over the stationary globe.
    Draw each line of lashes along the new edge and relight the fold."""
    box=(slice(40,72),slice(120,192))
    pixel=untile(ids,W)[box].copy()
    bank=banks.reshape(-1,W//8)[5:9,15:24].copy()
    if closed or gaze:
        eye=pic[box].copy()
        y,x=np.indices((32,72))
        def curve(coords):
            return np.interp(x,*zip(*coords))
        upper=curve([(6,29),(11,19),(14,16),(19,13),(27,13),
                     (36,14),(46,16),(55,18),(65,19)])
        lower=curve([(6,29),(15,26),(22,25),(33,24),(41,23),(56,21),(65,19)])
        if gaze:
            mask=(x>=14)&(x<=44)&(y>=upper)&(y<=lower)
            iris=eye[y,(x-gaze).clip(0,71)]
            eye[mask]=iris[mask]
        if closed:
            new=(1-closed)*upper+closed*lower
            k=(x>=6)&(x<=65)
            # Clear the upper lashes and pull a pink highlight over the iris.
            flesh=k&(y>=curve([(6,10),(10,7),(30,5),(47,7),(61,15),(65,18)]))&(y<=new)
            eye[flesh]=[203,78,136]
            hot=np.hypot((x-29)*.57,y-12)
            eye[flesh&(hot<14)]=[244,118,124]
            eye[flesh&(hot<11)]=[254,159,135]
            eye[flesh&(hot<7)]=[255,181,160]
            eye[flesh&(hot<3)]=[255,230,204]
            eye[flesh&(x<12)]=[151,43,122]
            eye[flesh&(x>42)&((x+y)%3==0)]=[161,53,124]
            crease=upper-7+closed*2
            eye[flesh&(abs(y-crease)<.65)]=[148,47,98]
            thick=np.interp(x,[6,13,31,42,55,65],[1,3,3.8,5.1,5,1.3])
            edge=new-thick
            eye[flesh&(y>edge-1.6)]=[116,31,102]
            eye[k&(y>edge)&(y<=new+.5)]=[6,3,37]
            for u,length in [(12,3),(20,2),(27,2),(37,3),(44,4),(51,4),(56,3),(60,4)]:
                # The eyelashes fan out toward the temple as the eye closes.
                for j in range(length+1):
                    xi=u+int(j*(u-27)/24)
                    yi=int(new[0,u]+j*closed)-round((1-closed)*(thick[0,u]+j))
                    if 0<=yi<32:
                        eye[yi,xi:xi+1+int(j<length)]=[9,4,36]
        rgb=LEVEL[(pal[:,1:,None]>>np.array([1,5,9]))&7]
        delta=tiles(eye)[:,None,:,None,:].astype(float)-rgb[None,:,None,:,:]
        cost=((delta*WEIGHT)**2).sum(-1)
        cost[:,0,:,-1]=np.inf
        bk=cost.min(-1).sum(-1).argmin(-1)
        ix=cost[np.arange(len(bk)),bk].argmin(-1)+1
        pixel=untile(ix,72)
        bank=bk.reshape(4,9)<<13
    names=(1350+np.arange(36).reshape(4,9))|bank|0x8000
    return pack(tiles(pixel))+words(names)


def flare():
    # Luminous lens over the conch transducer. Colours E and F are
    # instructions to the compositor when this tile uses sprite bank 3.
    y,x=np.mgrid[-16:16,-16:16]+.5
    d=np.hypot(x,y)
    out=bytearray()
    for level in range(8):
        radius=3+level*1.35
        lens=np.zeros(x.shape,np.uint8)
        lens[(d<radius)&(y+x<14)]=14
        lens[(d<radius*.54)]=4
        if level>=3:
            lens[(abs(d-radius-2)<.8)&(x+y<0)]=14
        out+=pack(tiles(lens).reshape(4,4,64).swapaxes(0,1))
    return bytes(out)


def formants():
    # Use the same frequency numbers and operator levels as the music.
    # Phase speed is slowed into the visible range. The 68000 adds the
    # partials and draws both halves of the display at presentation time.
    import sys
    sys.path.insert(0,str(ROOT/"music"))
    import compose
    import synth
    score=synth.Song()
    compose.siren(score)
    cue=np.zeros((768,12),np.uint8)
    for t,(duration,_,_,get) in score.fm[2].items():
        for i in range(duration):
            tones,levels,mask=get(i)
            cycles=np.array([(f&2047)<<(f>>11) for f in tones])*synth.FM_CLOCK/(144*2**21)
            command=cue[t-6144+i]
            command[0:4]=np.rint(cycles/cycles[0])*4
            command[4:8]=np.rint(cycles/(72,85,101,118))
            command[8:12]=np.rint(16*2**((12-np.array(levels))/19)).clip(0,15)
    a=np.arange(256)*(np.pi/128)
    gain=(48+np.rint(np.arange(16)[:,None]*np.sin(a))).astype(np.uint8)
    angle=np.arange(64)[:,None]*(np.pi/64)
    r=np.arange(32)
    x=(32+r*np.cos(angle)).astype(int)
    y=np.clip((31.5-r*np.sin(angle)).astype(int),0,31)
    addr=(x//8*4+y//8)*32+y%8*4+x%8//2
    return cue.tobytes()+gain.tobytes()+words(addr)


def main():
    pic=source("siren",W,H)
    p,idx,f=fit(pic,banks=4,dither=6,starts=6)
    reserve(p,idx,f)
    base=plate("oracle",p,idx,f|0x8000,W)
    v=(p[0,:,None]>>np.array([1,5,9]))&7
    glint=int(v.sum(1).argmax())
    plane,mask=braid(glint)
    a=tiles(plane)
    end=plate("prism",p,a,np.full(len(a),0x8000),512,base)
    assert end<=1350
    poses=b''.join(pose(pic,p,idx,f,closed=closed/5) for closed in range(6))
    poses+=pose(pic,p,idx,f,gaze=3)+pose(pic,p,idx,f,gaze=-2)
    ensure(ASSET/"prism.bin",mask+spectrum()+poses+flare()+formants())


if __name__=="__main__":
    main()
