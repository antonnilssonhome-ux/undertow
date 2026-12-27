"""UNDERTOW wordmark, constructed on the native pixel grid, and the sky."""
from art import *
import cv2

# Horizon shares the sky palette with the stars, birds and live wake.
METAL=colors("000 001 012 024 136 347 277 467 577 777 776 753 236 214 425 336")


def logo():
    """Lay Coda's fully opened sprites out on Horizon's scrolling plane."""
    from coda import lettering
    # Eight letters, eight widths per letter. Each 2x2 sprite stores
    # tiles in column order. The title occupies x=61..258 on screen.
    data=np.frombuffer(lettering(),np.uint8,count=8*8*128)
    full=data.reshape(8,8,2,2,8,4)[:,-1]
    glyphs=np.stack((full>>4,full&15),axis=-1).transpose(0,2,3,1,4,5).reshape(8,16,16)
    face=np.zeros((64,304),np.uint8)
    for i,glyph in enumerate(glyphs):
        x=61+26*i-8
        face[22:38,x:x+16]=glyph
    # A one-pixel ink edge separates fine strokes from the sunlit clouds.
    # Preserve the orbital shading with the sunset's existing colours.
    ink=np.array([0,0,0,0,0,13,0,12,5,7,8,9],np.uint8)
    edge=cv2.dilate(face,np.ones((3,3),np.uint8))
    return np.where(face,ink[face],(edge!=0).astype(np.uint8))


def wordmark(p):
    face=tiles(logo())
    last=plate("wordmark",p,face,np.full(len(face),0x6000,np.uint16),304,820,1)
    assert (last-820)*32<=3648


def wing_art():
    """Three angular wing spans, each flexing between four silhouettes."""
    data=bytearray()
    for w in [8,16,24]:
        h=8 if w<24 else 16
        for tip in [-.42,-.19,.06,.36]:
            p=np.zeros((h,w),np.uint8)
            for x in range(w):
                a=abs(2*(x+.5)/w-1)
                y=int(h*(.5+a*tip-(1-a)*.15))
                p[y:y+1+int((1-a)*h*.105),x]=1
                if w>8 and a<.22:
                    p[y+1:y+3,x]=2
                    p[y,x]=11
            data.extend(pack(p.reshape(h//8,8,w//8,8).transpose(2,0,1,3)))
    return data


def sunset(dither=8):
    # Keep the three ink banks indexed by flight.c's twilight translation.
    # A shared pattern must translate identically in all its map cells.
    p=np.array([
        colors("000 312 723 202 144 513 102 731 302 313 613 413 721 234 212 155"),
        colors("000 522 763 502 721 212 712 612 244 731 602 711 202 752 512 764"),
        colors("000 302 102 721 502 002 212 512 752 402 112 712 312 612 403 412"),
        METAL])
    ink=LEVEL[(p[:3,1:,None]>>np.array([1,5,9]))&7]
    rgb=tiles(source("horizon",384,160)[:136].astype(np.float32))
    rank=np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]],np.float32)
    rgb+=(np.tile(rank,(2,2)).reshape(1,64,1)-7.5)*(dither/16)
    cost=np.sum(((rgb[:,None,:,None,:]-ink[None,:,None,:,:])*WEIGHT)**2,axis=-1)
    banks=cost.min(-1).sum(-1).argmin(1)
    idx=cost[np.arange(len(rgb)),banks].argmin(-1)+1
    names=np.zeros((32,64),np.uint16)
    patterns=bytearray()
    lookup={}
    for i,(bank,pat) in enumerate(zip(banks,idx.reshape(-1,8,8))):
        key=(bank,pack(pat))
        if key not in lookup:
            tile=1+len(patterns)//32
            patterns.extend(key[1])
            for tag,v,h in [(0,1,1),(2048,1,-1),(4096,-1,1),(6144,-1,-1)]:
                lookup.setdefault((bank,pack(pat[::v,::h])),tile|tag)
        names[i//48,i%48]=lookup[key]|(bank<<13)
    # Keep the fixed reverse upload schedule. Give repeated cells their
    # own copies to fill any unused slots, preserving tile flip flags.
    seen=set()
    for y,x in np.ndindex(17,48):
        tile=int(names[y,x])&2047
        if len(patterns)>=753*32:
            break
        if tile in seen:
            names[y,x]=(names[y,x]&0xf800)|(1+len(patterns)//32)
            patterns.extend(patterns[(tile-1)*32:tile*32])
        seen.add(tile)
    # Flight replaces the lower sky first. Sort copies back into spatial
    # order so the last pattern slots never serve the top of the sky.
    ordered=bytearray()
    slots={}
    for y,x in np.ndindex(17,48):
        tile=int(names[y,x])&2047
        if tile not in slots:
            slots[tile]=len(ordered)//32+1
            ordered.extend(patterns[(tile-1)*32:tile*32])
        names[y,x]=(names[y,x]&0xf800)|slots[tile]
    return p,names,ordered


if __name__=="__main__":
    p,names,patterns=sunset()
    assert len(patterns)==753*32, len(patterns)//32
    ensure(ASSET/"horizon.tiles",words(p)+words(names)+words([1,len(patterns)])+patterns)
    wordmark(p)
    ensure(ASSET/"wings.chr",wing_art())
