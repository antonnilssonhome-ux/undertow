"""Fit one repeating light pattern to Current's two moving glass faces.

This is an offline constraint on the surface texture. The ROM stores just
one 256 by 64 light, 8192 bytes. The two faces, their depth order, width,
angle, distance, palette phase and controller response are live on the CPU.
The fit covers the natural take. Playing a note can steer off that path.
"""
from pathlib import Path
import math
import sys
import numpy as np


def samples(glass, color, projection):
    """Match the visible front face with its candidate sprite texels.

    A source point needs to occur in shadow, normal light and highlight.
    The back face can have fewer light levels. Ignore its contribution
    and ignore both illuminated metal rails, to leave some margin.
    """
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"music"))
    import compose
    song=compose.Song()
    compose.current(song)
    bass=song.low[88*96:96*96]
    sys.path.pop(0)
    sine=np.array([round(256*math.sin(math.tau*i/256)) for i in range(256)])
    size=np.frombuffer(projection,">u2").reshape(64,256,2).astype(int)
    ink=np.frombuffer(color,">u2").reshape(-1,3)
    rgb=(((ink[:,:,None]>>np.array([1,5,9]))&7)@[1,8,64]).astype(np.int32)
    y=np.arange(224)
    x=np.arange(32,288)
    ids=[]
    texels=[]
    for t in range(61,619):
        # The first and last ranks in the tour are intentionally tinted.
        # Between these endpoints every field contains all 512 base inks.
        turn=t+(t*t>>10)
        phase=spin=0
        theta=32768
        radius=25
        if t<320:
            taper=min(320-t,96)
            radius+=taper>>2
            spin=taper*(980+sine[t&255])>>8
            theta-=(320-t)*taper*8
            if t<88:
                radius=radius*t//88
        elif t<544:
            phase=min(t-320,544-t,64)
        else:
            d=t-544
            radius+=min(d//4,25)
            spin=d*5
            theta+=12*d*d
        radius+=bass[t]>>2
        origin=3*t if t<88 else turn+169
        # The CRAM port is a line ahead of the vertical scroll fetch.
        # The last interrupt shuts itself off before vertical blank.
        rows=rgb[origin+np.minimum(y+1,222)]
        i=(turn+y)&255
        ph=(sine[(2*i+45)&255]+sine[(i-29)&255])<<5
        angle=((ph+theta+spin*y)>>8)&255
        left,right=size[radius+(sine[i]>>7),angle].T
        band=(i&63)<6
        center=((left-right)>>1)-96+(sine[(i+46)&255]>>4)
        delta=0
        if phase:
            delta=(sine[(i*2)&255]*50>>8)-(sine[((i+phase)*2)&255]*50>>8)-(phase*5>>3)
            back_a=band^(sine[(i*2+64)&255]>0)
            back_b=~back_a
        else:
            back_a=band&(left<right)
            back_b=band&(left>=right)
        a=glass[left[:,None],(x[None,:]-(center-delta)[:,None])&511]
        b=glass[right[:,None],511-((x[None,:]-(center+delta)[:,None])&511)]
        a[back_a]=0
        b[back_b]=0
        pixel=np.where(a!=0,a,b)
        v,u=np.nonzero(pixel>=13)
        ids.append(rows[v,pixel[v,u]-13]+512*(t-61))
        texels.append((((v+2*turn)&63)*256+u).astype(np.int32))
    return np.concatenate(ids),np.concatenate(texels)


def fit(q,glass,color,projection):
    """Nudge a caustic edge without removing another colour's last sample.

    Index the incidence relation in both directions. Each changed texel
    affects hundreds of fields, so consider all its other uses before
    changing it. Keep the flecks of starlight fixed.
    """
    groups,px=samples(glass,color,projection)
    value=np.where(q==15,0,np.where(q==14,2,np.where(q==0,1,3))).ravel()
    original=value.copy()
    total=(619-61)*512
    # Forward index of candidates per field and colour.
    order=np.argsort(groups,kind="stable")
    peers=px[order]
    starts=np.r_[0,np.cumsum(np.bincount(groups,minlength=total))]
    # Reverse index of constraints touched by each sprite texel.
    order=np.argsort(px,kind="stable")
    covers=groups[order]
    ends=np.r_[0,np.cumsum(np.bincount(px,minlength=len(value)))]
    del order
    def counts():
        return np.bincount(groups*4+value[px],minlength=total*4).reshape(-1,4)
    hist=counts()
    g,v=np.where(hist[:,:3]==0)
    frozen=original==3
    for n in np.argsort(np.diff(starts)[g],kind="stable"):
        key,out=g[n],v[n]
        if hist[key,out]:
            continue
        opts=peers[starts[key]:starts[key+1]]
        opts=opts[~frozen[opts]]
        # Prefer growing an existing reflection to placing a lone dot.
        near=(opts[:,None]+np.array([1,-1,256,-256,255,-255,257,-257]))&16383
        neighbors=value[near]
        gain=(neighbors==out)@np.array([12,12,8,8,3,3,3,3])
        loss=(neighbors==value[opts,None])@np.array([5,5,4,4,2,2,2,2])
        cost=loss-gain+np.abs(value[opts]-out)*12
        for i in np.argsort(cost,kind="stable"):
            p=opts[i]
            old=value[p]
            uses=covers[ends[p]:ends[p+1]]
            if (hist[uses,old]<=1).any():
                continue
            hist[uses,old]-=1
            hist[uses,out]+=1
            value[p]=out
            frozen[p]=True
            break
    if counts()[:,:3].min()<1:
        raise ValueError("Check glass and operator coverage for the revised arrangement")
    print("Current",np.count_nonzero(original!=value),"of",value.size,
          "operator placements adjusted for",total*3,"colour constraints")
    surface=q.copy().ravel()
    for i,op in enumerate((15,0,14)):
        surface[value==i]=op
    return surface.reshape(q.shape)
