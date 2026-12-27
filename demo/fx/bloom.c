/* Seven lights in a shared potential. The surface boundary has no
   particular owner, so the lobes fuse as they approach one another. */
#include "fx.h"

extern const struct {
    u16 palette[64];
    u16 kernel[8][8][10][12];
    u16 top[32768],bottom[32768],patch[16384];
    u8 tiles[1056*32];
    u16 dye[64][48];
    u8 glints[64*32];
    u16 bytes,map[64][64],shift[1248][2],bands[2][22];
    u8 backdrop[];
} bloom_data;
extern void bloom_add(const void *src,void *dst);
extern void bloom_compose(void *grid,void *map,const u16 *top,const u16 *bottom,
                          const u16 *index,const u8 *mask);

typedef struct {
    u16 field[30][40];
    u16 map[28][64];
    Sprite s[64];
    u32 coverage[10],column[29];
    u16 scroll[2];
    u16 stars,light;
#if LINK_BLOOM
    u16 grid,ink[64];
#endif
#if LINK_OPTICS
    u16 warm,stage;
#endif
} Bloom;
#if LINK_OPTICS || LINK_BLOOM
/* The ray atlases and the hidden sprite bank grow below this point. */
#define B (*(Bloom *)(work+40960))
_Static_assert(40960+sizeof(Bloom)<=sizeof(work),"bloom overlap");
extern void optics_prepare(u16 step);
extern void optics_stage(u16 step);
extern const u16 optic_pal[];
#else
#define B (*(Bloom *)work)
#endif

static void reset_field(void)
{
    memset(&B,0,sizeof B);
#if LINK_OPTICS
    const u8 *grid=bloom_data.backdrop+175*32;
    for(u16 i=0;i<12;i++)
        memcpy(B.map[4+i]+48,grid+(191+i)*32,32);
#endif
    for (u16 i=0;i<29;i++) {
        u16 a=i/5,b=(i+11)/5;
        u16 mask=(255>>a)&(255<<(7-b));
        B.column[i]=mask*0x01010101;
    }
}

void bloom_init(void)
{
    reg(16,0x11);
    reg(5,0x68);
    reg(13,0x35);
    reg(12,0x89);
    vram(32,bloom_data.tiles,sizeof bloom_data.tiles);
#if LINK_OPTICS
    const u8 *grid=bloom_data.backdrop+175*32;
    vram(1057*32,bloom_data.backdrop,175*32);
    vram(1360*32,bloom_data.glints,sizeof bloom_data.glints);
    vram(PLANE_B,bloom_data.map,sizeof bloom_data.map);
    vram(1451*32,grid,85*32);
    vram(0xce00,grid+85*32,16*32);
    vram(0xd140,grid+101*32,22*32);
    vram(0xd780,grid+123*32,68*32);
#else
    vram(1057*32,bloom_data.backdrop,bloom_data.bytes);
    vram(1440*32,bloom_data.glints,sizeof bloom_data.glints);
    vram(PLANE_B,bloom_data.map,sizeof bloom_data.map);
#endif
    cram(0,bloom_data.palette,128);
    reset_field();
#if LINK_BLOOM
    B.grid=9;
#endif
}

static inline void light(s16 x,s16 y)
{
    x=limit(x,40,271);
    y=limit(y,40,183);
    u16 i=(x>>3)-5,j=(y>>3)-4;
    u16 n=B.stars++;
#if LINK_OPTICS
    u16 tile=(B.stage?705:1360)+(((B.light+n)&3)<<4);
#else
    u16 tile=1440+(((B.light+n)&3)<<4);
#endif
    spr(B.s,n,x-16,y-16,HI|P3|tile,SHAPE(4,4));
    u32 *m=(u32 *)((u8 *)B.coverage+(j&~1));
    u32 mask=B.column[i];
    m[0]|=mask;
    m[1]|=mask;
    m[2]|=mask;
    bloom_add(bloom_data.kernel[y&7][x&7],
              &B.field[j][i]);
}

#if LINK_BLOOM
void bloom_prime(u16 stage)
{
    if (stage<8) {
        u16 offset=stage<<12;
        vram(32+offset,bloom_data.tiles+offset,4096);
    } else if (stage==8) {
        vram(32+32768,bloom_data.tiles+32768,1024);
        reset_field();
    } else if (stage<=10) {
        u16 half=stage-9;
        vram(PLANE_B+4096*half,bloom_data.map[half*32],4096);
    } else if (stage<=12) {
        u16 offset=(stage-11)*2800;
        vram(1057*32+offset,bloom_data.backdrop+offset,2800);
    } else if (stage==13) {
#if LINK_OPTICS
        vram(1360*32,bloom_data.glints,sizeof bloom_data.glints);
#else
        vram(1440*32,bloom_data.glints,sizeof bloom_data.glints);
#endif
    }
}

void bloom_seed(s16 x,s16 y,u16 level)
{
    memset(B.coverage,0,sizeof B.coverage);
    B.stars=0;
    light(x,y);
    bloom_compose(B.field,B.map,bloom_data.top+16384,bloom_data.bottom+16384,
                  bloom_data.patch,((u8 *)B.coverage)+1);
    vram(PLANE_A+2*128,B.map[2],13*128);
    tint(B.ink,bloom_data.palette,48,lo(16,level*2));
    if (level>=4) {
        /* The photographic tentacles and the procedural ones share
           the same inks for the last seven ticks of the handover. */
        reg(4,7);
        u16 age=11-level;
        vram(0xd400,bloom_data.shift[age*3],896);
        B.scroll[1]=14+(wave(-age)>>5);
        vsram(0,B.scroll,4);
        u16 v=lo(16,level*2-2);
        tint(B.ink+48,bloom_data.palette+48,16,v);
        tint(B.ink+52,bloom_data.bands[0]+(10+(age>>1))%11,11,v);
        cram(0,B.ink,128);
    } else cram(0,B.ink,96);
}

void bloom_join(void)
{
    reg(4,7);
    cram(96,bloom_data.palette+48,32);
}

/* The underwater grid will first be seen several seconds from now.
   Load it after the last of the film's sprite strips has disappeared. */
static void wire(void)
{
    u16 k=B.grid++;
    const u8 *grid=bloom_data.backdrop+175*32;
#if LINK_OPTICS
    static const u16 base[9]={1451,1475,1499,1523,1648,1674,1724,1748,1772};
    static const u16 cuts[10]={0,24,48,72,85,101,123,147,171,191};
    vram(base[k]*32,grid+cuts[k]*32,(cuts[k+1]-cuts[k])*32);
#else
    u16 off=k*768;
    vram(1232*32+off,grid+off,lo(768,203*32-off));
#endif
}
#endif

static void bell(u16 t,s16 cx,u16 hit,s16 shift)
{
    u16 count=lo(1+(t>>3),7);
    s16 age=limit(t-80,0,208);
    s16 spread=lo(t>>1,36)+(age>>2);
    s16 height=9+(age>>2);
    s16 cy=64+(age>>2)+(wave(t*3)>>5);
    s16 spin=t+shift;
    for (u16 i=0;i<count;i++) {
        s16 a=spin+i*37;
        s16 r=spread+(wave(a*3+spin)>>5)+(hit>>1);
        s16 x=cx+mul8(cosine(a),r);
        s16 y=cy+mul8(wave(a),height);
        light(t<8?cx:x,y);
    }
}

static void dance(u16 t,u16 hit,s16 shift)
{
    u16 mix=lo(t-384,64);
    u16 settle=limit(704-t,0,64);
    s16 spin=t+shift;
    s16 reach=82-(shift>>1);
    for (u16 i=0;i<7;i++) {
        s16 a=spin+i*37;
        s16 x=160+mul8(cosine(a*2),reach)+mul8(wave(t*2+i*11),18);
        s16 y=112+mul8(wave(a*3),51+hit);
        if (mix<64) {
            s16 px=160+mul8(cosine(a),88);
            s16 py=112+mul8(wave(a),61);
            x=px+mul8(x-px,mix<<2);
            y=py+mul8(y-py,mix<<2);
        } else if (t>=640) {
#if LINK_OPTICS
            /* The five inner lights settle into a regular crown.
               The two outer lights mark the first reflected pair. */
            a=t+148+51*(i-4);
            s16 u=i==0?-104:i==1?111:4+mul8(cosine(a),31);
            s16 v=i<2?-5:-5+mul8(wave(a),31);
#else
            s16 u=i==0?-103:i==1?103:mul8(cosine(a),31);
            s16 v=i<2?0:mul8(wave(a),31);
#endif
            x=160+u+mul8(x-160-u,settle<<2);
            y=112+v+mul8(y-112-v,settle<<2);
        }
        light(x,y);
    }
}

#if LINK_OPTICS
static inline void clip_column(u16 x,u16 height)
{
    u16 outer=height>4;
    u16 rows=height&3;
    u16 tile=HI|P2|(1+4*x);
    u16 dx=100+x*8;
    u16 top=tile+(outer?0:64)+4-rows;
    u16 bottom=tile+(outer?192:128);
    spr(B.s,B.stars++,dx,107-8*height,top,SHAPE(1,rows));
    spr(B.s,B.stars++,dx,107+(outer?32:0),bottom,SHAPE(1,rows));
}

static void crystallize(u16 t)
{
    /* A lens grows inside the field. Narrow partial columns trace the
       circular edge. Whole rows use wide sprites to save SAT slots. */
    u16 r=t-744;
    if(r>=10) B.stars=2;
    if(r>=16) {
        B.stars=0;
        for(u16 col=0;col<16;col++) {
            spr(B.s,B.stars++,100+32*(col&3),43+32*(col>>2),
                HI|P2|(1+16*col),SHAPE(4,4));
        }
        for(u16 side=0;side<2;side++) {
            if(t<760+2*side) break;
            u16 width=t-759-2*side;
            u16 x=side?272:56;
            u16 first=HI|(side?P1:P0)|(257+64*side);
            if(width>=4) {
                for(u16 i=0;i<4;i++)
                    spr(B.s,B.stars++,x-32+32*(i&1),75+16*(i&2),first+16*i,SHAPE(4,4));
            } else {
                const u8 *extent=bloom_data.backdrop+bloom_data.bytes+512+16*width;
                for(u16 i=4-width;i<4+width;i++) {
                    u16 h=extent[i<4?3-i:i-4];
                    u16 tile=first+4*i;
                    u16 dx=x-32+8*i;
                    spr(B.s,B.stars++,dx,107-8*h,tile+4-h,SHAPE(1,h));
                    spr(B.s,B.stars++,dx,107,tile+32,SHAPE(1,h));
                }
            }
        }
        return;
    }
    const u8 *extent=bloom_data.backdrop+bloom_data.bytes+512+8*r;
    u16 wide=0;
    for(u16 i=0;i<8;i++) {
        u16 h=extent[i];
        if(!h) break;
        if(h>=4) wide++;
        if(h==4) continue;
        clip_column(7-i,h);
        clip_column(8+i,h);
    }
    for(u16 k=8-wide;k<8+wide;) {
        u16 count=lo(4-(k&3),8+wide-k);
        spr(B.s,B.stars++,100+8*k,75,HI|P2|(65+4*k),SHAPE(count,4));
        spr(B.s,B.stars++,100+8*k,107,HI|P2|(129+4*k),SHAPE(count,4));
        k+=count;
    }
}
#endif

/* Keep the palette calculation out of the spill-heavy field loop.
   The sequence holds A, passes through B and C, then returns via D. */
static __attribute__((noinline)) void hue(u16 t,s16 shift)
{
    u16 color=t<192?0:t<672?(t-192)>>3:60+((t-672)>>4);
    cram(0,bloom_data.dye[(color+shift)&63],96);
}

void bloom_draw(u16 t)
{
#if LINK_BLOOM
    if (t && B.grid<9) wire();
#endif
    for (u16 i=0;i<10;i++) B.coverage[i]=0;
    u16 roll=(-t*3)&1023;
    u16 hit=pulse(t)>>4;
    s16 shift=0;
    if (solo_level && t<688) {
        s16 force=lo(solo_level,lo(t,688-t));
        shift=force+(playing_bend(force)>>1);
    }
    B.light=t<384?t>>3:div_u(t,6);
    B.stars=0;
#if LINK_OPTICS
    if(t>=600 && B.warm<112) optics_prepare(B.warm++);
    if(t>=704) {
        /* Any orientation of the crown now fits in tiles 385..704. */
        if(!B.stage) {
            vram(705*32,bloom_data.glints,sizeof bloom_data.glints);
            B.stage=1;
        } else if(B.stage<14 || (t>=736 && B.stage<20)) {
            optics_stage(B.stage++);
        }
    }
#endif
    s16 cx=160+bloom_data.shift[roll+62][1]-416;
    if (t>320 && t<384) cx=160+mul8(cx-160,(384-t)<<2);
    if (t<384) bell(t,cx,hit,shift);
    else dance(t,hit>>1,shift);
    bloom_compose(B.field,B.map,bloom_data.top+16384,bloom_data.bottom+16384,
                  bloom_data.patch,((u8 *)B.coverage)+1);
#if LINK_OPTICS
    if(t>=744) crystallize(t);
    if(B.stage>1) vram(PLANE_A+4*128,B.map[4],18*128);
    else if(t>=704) vram(PLANE_A+2*128,B.map[2],24*128);
    else
#endif
    vram(PLANE_A,B.map,sizeof B.map);
    B.s[B.stars-1].link&=0xff00;
    vram(0xd000,B.s,B.stars*8);
#if LINK_OPTICS
    /* Row 32 of the old background is just above the frame. Let the
       VDP see the new sprite table address before its next Y/link fill. */
    if(t>=764) {
        vram(SAT,B.s,B.stars*8);
        reg(5,0x78);
    }
#endif
    vram(0xd400,bloom_data.shift[roll],896);
    if (t<240) B.scroll[1]=14+(wave(t)>>5);
    else if (t<384) B.scroll[1]=10-((t-240)*7>>2);
    else B.scroll[1]=272+(wave(t*2)>>4);
#if LINK_OPTICS
    if(t>=736) B.scroll[1]+=(t-736)>>1;
#endif
    vsram(0,B.scroll,4);
    hue(t,shift);
#if LINK_OPTICS
    if(t>=728)
        cram(64,bloom_data.backdrop+bloom_data.bytes+lo(15,t-728)*32,32);
    if(t>=760) cram(0,optic_pal+48,32);
    if(t>=762) cram(32,optic_pal+16,32);
#endif
    cram(104,bloom_data.bands[t>=384]+(10-(t>>1)%11),22);
}
