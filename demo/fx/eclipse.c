/* The blue planet crosses its star, and the light on the far side is
   the same sun that appears at the start of the loop. */
#include "fx.h"

#if LINK_HORIZON
#include "sunrise.h"
extern const struct {
    u8 edge[80*32];
    u16 table[8][64];
    u8 disc[SOLAR_BYTES];
    u16 sky[17][48],star[17][16];
} sunrise;
extern const Plate art_horizon,art_wordmark;
extern void horizon_extra(void);
extern void dawn_sparks(u16 age,s16 centre);
extern s16 *dawn_tide(void);
extern void eclipse_irq(void),eclipse_reset(void);
extern void sun_lines(void *v,void *h,s32 q,s32 dq,s16 clip,s16 cx,s16 bx);
extern void sun_reflect(void *v,void *h);
extern void water_lines(s16 *h,s16 *v,const s16 *deep,const s16 *surface,
                        s16 sky_x,s16 type_x,s16 type_y);

typedef struct {
    u16 page,batch;
    s16 vertical[2][228][2],horizontal[224][2],*phase;
    u16 colors[64],crown[4];
    Sprite s[44];
} Eclipse;
#define E (*(Eclipse *)(work+8192))
_Static_assert(sizeof(Eclipse)<=8192,"eclipse");
_Static_assert(SOLAR_BYTES<=2048,"solar chords");
#define RIM (0xd000/32)
#define DISC 1320

static const u16 halo[]={
    MD_RGB(2,0,1),MD_RGB(6,1,1),MD_RGB(7,5,2),MD_RGB(7,7,7)
};

static u16 corona(Sprite *s,u16 n,s16 x,s16 y,u16 bank,u16 turn)
{
    s16 dx=mul8(cosine(turn),55),dy=mul8(wave(turn),55);
    spr(s,n++,x+dx-16,y+dy-16,HI|bank|(RIM+64),SHAPE(4,4));
    for (u16 i=0;i<4;i++) {
        s16 u=i&1?-1:1, v=i&2?-1:1;
        s16 left=x-(i&1?32:0),top=y-(i&2?32:0);
        u16 f=HI|bank|(i&1?HF:0)|(i&2?VF:0);
        spr(s,n++,left+u*32,top,f|(RIM+16),SHAPE(4,4));
        spr(s,n++,left,top+v*32,f|(RIM+32),SHAPE(4,4));
        spr(s,n++,left+u*32,top+v*32,f|(RIM+48),SHAPE(4,4));
    }
    return n;
}

u16 eclipse_rim(Sprite *s,u16 n,u16 t,s16 cx,s16 cy)
{
    if (t>=432 && t<472) {
        u16 offset=((t-432)>>1)<<7;
        vram(RIM*32+offset,sunrise.edge+offset,128);
    }
    if (t<690) return n;
    u16 level=lo(16,6+((t-690)>>1));
    tint(E.crown,halo,4,level);
    cram(112,E.crown,8);
    return corona(s,n,cx,cy,P3,228-(720-t));
}

void eclipse_setup(u16 landing)
{
    E.page=E.batch=0;
    E.phase=dawn_tide();
    vram(0xa000,sunrise.table,1024);
    vram(DISC*32,sunrise.disc,SOLAR_BYTES);
    if (!landing) vram(RIM*32,sunrise.edge,sizeof sunrise.edge);
    /* With its fourteen occupied rows gone, the orbital surface table
       is a blank B plane while the title landscape is transferred. */
    if (landing) vram_clear(PLANE_A+6*128,14*128);
    reg(2,0x28); reg(4,landing?6:7);
    reg(11,3); reg(12,0x81);
    set_hint(eclipse_irq);
    set_scan_start(eclipse_reset);
    reg(0,0x14);
}

static void rebuild(void)
{
    u16 k=E.batch++;
    if (k<8) {
        u16 offset=k*3072;
        vram(32+offset,art_horizon.tiles+offset,lo(3072,art_horizon.bytes-offset));
    } else if (k==8) {
        vram(PLANE_B,art_horizon.map,4096);
    }
    else if (k==9) {
        /* Keep the last halo sprites' four inks off the landscape. */
        reg(4,7);
        vram(820*32,art_wordmark.tiles,art_wordmark.bytes);
    } else if (k==11) vram(PLANE_A,art_wordmark.map,4096);
    else if (k==12) horizon_extra();
}

/* Age 48 is the first displayed frame of a fresh boot. */
void eclipse_draw(u16 age)
{
    if (!age) eclipse_setup(1);
    else if (age<48 && E.batch<13) rebuild();
    s16 tick=age-48;
    s16 pan=wave(tick>>1)>>5;
    s16 mix=(256-cosine(lo(128,div_u(age*8,3))))>>1;
    s16 cy=88+mul8(mix,37);
    s16 cx=158+mul8(mix,1+pan);
    s16 radius=56-mul8(mix,26);
    if (age>=46) radius=76-lo(76,age);
    s16 clip=lo(60,(age*age)>>4);
    s16 (*v)[2]=E.vertical[E.page];
    E.page^=1;
    sun_lines(v,E.horizontal,product(radius,radius)-product(cy,cy),
              cy*2-1,clip,cx-256,pan-32);
    water_lines(E.horizontal[136],v[136],E.phase+(u8)(tick*3),
                E.phase+(u8)(-tick*7),pan-32,0,0);
    sun_reflect(v,E.horizontal);
    vram(HSCROLL,E.horizontal,896);
    raster(v);
    u16 light=age<16?0:div_u(age-16,5);
    u16 heat=age<36?0:lo(16,(age-36)>>1);
    memcpy(E.colors,sunrise.sky[light],96);
    memcpy(E.colors+48,sunrise.star[heat],32);
    u16 n=0;
    if (age<10) {
        n=corona(E.s,n,158-((age*age)>>3),88,P2,228+age);
        tint(E.colors+40,halo,4,16-div_u(age*16,10));
    }
    if (age<16) sat(E.s,n);
    else dawn_sparks(age,cx+(radius>clip?radius-clip:0));
    cram(0,E.colors,128);
}
#endif
