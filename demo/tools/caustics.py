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


# The double helix is open between these ticks. Keep in step with current.c.
OPEN,CLOSE=192,576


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
    # Only solid cells of the glass bank carry priority. The outline sits
    # in unlit cells, so its pixels cannot reach all three light levels.
    solid=(glass.reshape(64,8,64,8)!=0).all((1,3))
    solid[32:]=False
    lit=np.repeat(np.repeat(solid,8,0),8,1)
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
        if t<OPEN:
            taper=min(OPEN-t,96)
            radius+=taper>>2
            spin=taper*(980+sine[t&255])>>8
            theta-=(OPEN-t)*taper*8
            if t<88:
                radius=radius*t//88
        elif t<CLOSE:
            phase=min(t-OPEN,CLOSE-t,64)
        else:
            d=t-CLOSE
            radius+=min(d//4,25)
            spin=d*6
            theta+=17*d*d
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
        u=(x[None,:]-(center-delta)[:,None])&511
        a=np.where(lit[left[:,None],u],glass[left[:,None],u],0)
        u=511-((x[None,:]-(center+delta)[:,None])&511)
        b=np.where(lit[right[:,None],u],glass[right[:,None],u],0)
        a[back_a]=0
        b[back_b]=0
        pixel=np.where(a!=0,a,b)
        v,u=np.nonzero(pixel>=13)
        ids.append(rows[v,pixel[v,u]-13]+512*(t-61))
        texels.append((((v+2*turn)&63)*256+u).astype(np.int32))
    return np.concatenate(ids),np.concatenate(texels)


def settle(value,original,hist,groups,peers,starts,covers,ends):
    """Remove loose dots left by the greedy pass without losing a colour.

    Lift one adjusted texel at a time. Give each constraint that depended
    on it a new texel along an existing edge. Keep the result only if the
    whole pattern becomes smoother, otherwise put everything back.
    """
    near=np.array([1,-1,256,-256,255,-255,257,-257])
    bond=np.array([10,10,7,7,4,4,4,4])
    star=original==3
    def rough(p,v):
        n=value[(np.asarray(p)[...,None]+near)&16383]
        return np.where(n==3,0,abs(n-np.asarray(v)[...,None]))@bond
    def put(p,v):
        uses=covers[ends[p]:ends[p+1]]
        np.subtract.at(hist,(uses,value[p]),1)
        np.add.at(hist,(uses,v),1)
        value[p]=v
    for sweep in range(12):
        moved=0
        loose=np.flatnonzero((value!=original)&~star)
        for p in loose[np.argsort(-rough(loose,value[loose]),kind="stable")]:
            old=value[p]
            choice=min((v for v in range(3) if v!=old),key=lambda v:(rough(p,v),v!=original[p]))
            gain=int(rough(p,old)-rough(p,choice))
            if gain<=0:
                continue
            log=[(p,old)]
            put(p,choice)
            uses=np.unique(covers[ends[p]:ends[p+1]])
            lost=uses[hist[uses,old]<1]
            ok=len(lost)<=24
            for key in lost if ok else ():
                if hist[key,old]:
                    continue
                opts=np.unique(peers[starts[key]:starts[key+1]])
                opts=opts[~star[opts]&(value[opts]!=old)&(opts!=p)]
                cost=rough(opts,np.full(len(opts),old))-rough(opts,value[opts])
                for i in np.argsort(cost,kind="stable"):
                    if gain-cost[i]<=0:
                        break
                    r,was=opts[i],value[opts[i]]
                    touched,count=np.unique(covers[ends[r]:ends[r+1]],return_counts=True)
                    if (hist[touched,was]<=count).any():
                        continue
                    log.append((r,was))
                    put(r,old)
                    gain-=int(cost[i])
                    break
                else:
                    break
                if not hist[key,old]:
                    break
            if ok and (hist[lost,old]>0).all():
                moved+=1
            else:
                for r,was in reversed(log):
                    put(r,was)
        if not moved:
            break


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
    settle(value,original,counts(),groups,peers,starts,covers,ends)
    if counts()[:,:3].min()<1:
        raise ValueError("Check glass and operator coverage for the revised arrangement")
    print("Current",np.count_nonzero(original!=value),"of",value.size,
          "operator placements adjusted for",total*3,"colour constraints")
    surface=q.copy().ravel()
    for i,op in enumerate((15,0,14)):
        surface[value==i]=op
    return surface.reshape(q.shape)
