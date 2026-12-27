/* The island sky was seen from a ringed ocean planet. */
#include "fx.h"

enum {
    TYPE=880, NAME=TYPE+8*32, NAME_LENGTH=5,
    MOON=NAME+NAME_LENGTH, NOVA=MOON+9, DARK=NOVA+32, LIGHT=1280
};

extern const struct {
    u16 sky_bytes,surface_bytes,palette[64];
    u16 sky[2048],world[2048];
    u8 shader[8192],extra[(DARK+32-TYPE)*32];
    u16 dusk[25][64];
    u8 tiles[];
} orbit;
extern void world_sample(void *dest,u16 phase);

typedef struct {
    u8 tiles[192*32];
    s16 scroll[2],vertical[2];
    Sprite s[80];
    u16 level;
} Planet;
#define G (*(Planet *)work)

#if LINK_HORIZON
extern u16 eclipse_rim(Sprite *s,u16 n,u16 t,s16 cx,s16 cy);
extern void eclipse_draw(u16 age);
_Static_assert(sizeof(Planet)<=8192,"orbit and eclipse overlap");
#endif

#if LINK_CODA
/* The lower halves of both maps still contain the departing sky.
   The last 64 lighting tiles wait until its sprite list relocates. */
#define RISING_SAT 0x9c00
#define RISING_SCROLL 0x9800
extern void orbit_cold(void);
extern u16 orbit_rider(Sprite *s,u16 t,u16 phase,s16 cx,s16 cy,const u16 *sky,u16 flare);
static u16 staging;

static void border(void)
{
    /* Continue the sparse stars for two rows. Rotate each band by a
       different number of characters to avoid vertical pairs. */
    const u16 *p=orbit.sky+28*64;
    vram(0xef00,p+64+13,29*2);
    vram(0xef00+29*2,p+64,13*2);
    vram(0xef80,p+27,15*2);
    vram(0xef80+15*2,p,27*2);
}

void coda_load(u16 stage)
{
    if(stage<6) {
        u16 offset=stage<<12;
        if(offset<orbit.sky_bytes)
            vram(193*32+offset,orbit.tiles+offset,lo(4096,orbit.sky_bytes-offset));
        if(stage==5)
            vram(MOON*32,orbit.extra+(MOON-TYPE)*32,(DARK-MOON)*32);
    } else if(stage==6) vram(PLANE_A,orbit.world,4096);
    else if(stage==7) vram(PLANE_B,orbit.sky,4096);
    else if(stage<10) {
        u16 offset=(stage-8)*3072;
        vram(LIGHT*32+offset,orbit.shader+offset,3072);
        if(stage==8) border();
    }
}

void coda_join(void)
{
    staging=0;
    G.level=24;
    reg(5,RISING_SAT>>9);
    reg(13,RISING_SCROLL>>10);
    reg(11,0);
    reg(12,0x89);
    reg(16,0x11);
}
#endif

void coda_init(void)
{
    reg(11,0);
    reg(12,0x89);
    G.level=99;
    vram(PLANE_B,orbit.sky,4096);
    vram(PLANE_A,orbit.world,4096);
    vram(193*32,orbit.tiles,orbit.sky_bytes);
    vram(LIGHT*32,orbit.shader,8192);
    vram(TYPE*32,orbit.extra,sizeof orbit.extra);
#if LINK_CODA
    orbit_cold();
    border();
    coda_join();
#endif
}

static u16 flare(u16 n,s16 x,s16 y,u16 level)
{
    spr(G.s,n++,x-8,y-8,(HI|P2|NOVA)+(lo(level,7)<<2),SHAPE(2,2));
    return n;
}

static s16 orbital(u16 q)
{
    u16 a=q>>8;
    return wave(a)+mul8(wave(a+1)-wave(a),(u8)q);
}

static u16 orbiting(u16 n,u16 t,s16 cx,s16 cy)
{
    s16 sa=orbital(42*t),ca=orbital(42*t+16384);
    s16 px=cx+mul8(ca,200)-mul8(sa,8);
    s16 py=cy+mul8(ca+sa,39);
    if (px>=-11 && px<332)
        spr(G.s,n++,px-12,py-12,HI|P2|MOON,SHAPE(3,3));
    u16 light=(pulse(t)&15);
    n=flare(n,cx+46,cy-36,4+(light>>2));
    for (u16 i=0;i<5;i++) {
        u16 phi=(t>>1)+51*i;
        s16 a=cosine(phi),b=wave(phi);
        s16 x=mul8(a,135)+mul8(b,13);
        s16 y=mul8(b,36)-mul8(a,45);
        if (b<0 && mag(x)<58) continue;
        n=flare(n,cx+x,cy+y,lo(5,(wave(phi*5)+256)>>7));
    }
    return n;
}

static u16 titles(u16 n,u16 t)
{
    if (t>=184) {
        for (u16 i=0;i<8;i++) {
            s16 age=t-184-12*i;
            if (age<0) break;
            s16 x=61+i*26;
            s16 y=172+((22-lo(age,22))>>1);
            u16 frame=lo(age>>2,7);
            spr(G.s,n++,x,y,(HI|P2|TYPE)+(i<<5)+frame*4,SHAPE(2,2));
            if (age<16) n=flare(n,x+7,y,7-(age>>1));
        }
    }
    if (t>=576) {
        /* UndaC spans the same 28 ticks as the original signature. */
        for (u16 i=0;i<NAME_LENGTH;i++) {
            s16 age=t-576-7*i;
            if (age<0) break;
            u16 ink=P3;
#if LINK_HORIZON
            if (t>=680) ink=P2;
#endif
            spr(G.s,n++,133+i*12,202,HI|ink|(NAME+i),0);
        }
        if (t>610) {
            u16 h=(wave(t*3+12)+256)>>7;
            if (t>=672 && t<702) h=7-((t-672)>>2);
            n=flare(n,120,205,h);
            n=flare(n,200,205,h);
        }
    }
    return n;
}

void coda_draw(u16 t)
{
#if LINK_HORIZON
    if (t>=720) {
        eclipse_draw(t-720);
        return;
    }
#endif
    s16 x=8+(wave(t>>1)>>6);
    s16 y=8+limit((s16)(t>>5)-8,-8,8);
#if LINK_CODA
    if(t<96) {
        u16 phase=div_u(t*4+1,3);
        s16 cx=168-x,cy=104-y;
        u16 n=orbit_rider(G.s,t,phase,cx,cy,orbit.palette,NOVA);
        y+=128+(cosine(phase)>>1);
        cy=104-y;
        G.scroll[0]=G.scroll[1]=-x;
        G.vertical[0]=G.vertical[1]=y;
        vram(RISING_SCROLL,G.scroll,4);
        vsram(0,G.vertical,4);
        n=orbiting(n,t,cx,cy);
        if(y<160) {
            for(u16 i=0;i<16;i++)
                spr(G.s,n++,cx-64+(i&3)*32,cy-64+(i>>2)*32,
                    (HI|P3|LIGHT)+i*16,SHAPE(4,4));
            world_sample(G.tiles,t);
            vram(32,G.tiles,orbit.surface_bytes);
        }
        G.s[n-1].link&=0xff00;
        vram(RISING_SAT,G.s,n*8);
        if(!t) vram(0xb800,G.s,n*8);
        else if(!staging) {
            vram(0xb800,orbit.shader+6144,2048);
            staging=1;
        }
        return;
    }
#endif
    G.scroll[0]=G.scroll[1]=-x;
    G.vertical[0]=G.vertical[1]=y;
    vram(HSCROLL,G.scroll,4);
    vsram(0,G.vertical,4);
    s16 cx=168-x,cy=104-y;
    u16 n=titles(0,t);
#if LINK_HORIZON
    if (t<680) n=orbiting(n,t,cx,cy);
    u16 level=t<72 ? t/3 : t<672 ? 24 : (720-t)>>1;
#else
    n=orbiting(n,t,cx,cy);
    u16 level=t<72 ? t/3 : t<676 ? 24 : lo((760-lo(t,760))/3,24);
#endif
    for (u16 i=0;i<16;i++) {
        u16 tile=LIGHT+i*16;
        if (level<19 && (i==6 || i==7)) tile=DARK+((i-6)<<4);
        spr(G.s,n++,cx-64+(i&3)*32,cy-64+(i>>2)*32,HI|P3|tile,SHAPE(4,4));
    }
    if (level!=G.level) {
        G.level=level;
        cram(0,orbit.dusk[level],128);
    }
#if LINK_HORIZON
    n=eclipse_rim(G.s,n,t,cx,cy);
#endif
    sat(G.s,n);
#if LINK_CODA
    /* Once the full disc is visible, hand the spare map area back to
       sprites. Refill the title bank in the time before its first note. */
    if(staging==1) {
        reg(16,1);
        reg(5,SAT>>9);
        reg(13,HSCROLL>>10);
        vram(RISING_SAT,G.s,n*8);
        staging++;
    } else if(staging<62) {
        u16 k=staging++-2;
        if(k<53) {
            u16 off=k*160;
            vram(TYPE*32+off,orbit.extra+off,k==52?32:160);
        } else {
            u16 off=(k-53)*160;
            vram(DARK*32+off,orbit.extra+(DARK-TYPE)*32+off,k==59?64:160);
        }
    }
#endif
    /* A note changes the longitude of the whole globe. Fold the
       moving origin into the 384-texel map without a division. */
    u16 longitude=t<384?t:t-384;
    if (solo_level && t>=96 && t<672) {
        u16 force=lo(solo_level,lo(t-96,672-t));
        /* Even displacements keep the one-texel spin alive during release. */
        longitude+=2*(2*force+playing_bend(force));
        if (longitude>=384) longitude-=384;
    }
    world_sample(G.tiles,longitude);
    vram(32,G.tiles,orbit.surface_bytes);
}
