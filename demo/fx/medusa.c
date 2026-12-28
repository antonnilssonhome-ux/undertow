#include "fx.h"

typedef struct {
    u16 palette[64];
    u8 base[1023][32];
    u8 shapes[4096][8];
    u16 hot[128];
    u32 offsets[384];
    u8 stream[];
} Film;
extern const Film film_data;
extern const u16 closeup_ink[64];
extern void film_detail(const u16 *codes, void *tile, u16 count);
extern void film_map(const u16 *codes, u16 *out, u16 bank, const u16 *literal);

#if LINK_BLOOM
#include "filament.h"
extern void film_strip(const u16 *names,const void *live,void *output);
extern void bloom_prime(u16 stage);
extern void bloom_seed(s16 x,s16 y,u16 level);
#endif
#if LINK_MEDUSA
#include "exposure.h"
extern void film_line(const void *codes,u16 *out,u16 bank,const void *literal);
#endif

typedef struct {
    u8 detail[184][32];
    u16 map[28][64];
    u16 bank;
    u16 pressure;
    u16 near;
    Sprite dust[36];
    u16 pal[9][64];
    s16 ripple[12][288];
#if LINK_MEDUSA
    u16 filter[64],other;
#endif
#if LINK_BLOOM
    Sprite strip[44];
    u16 stage,ink[16];
    u8 piece[38][256];
#endif
} Frame;
_Static_assert(sizeof(Frame)<40960,"film and bell overlap");
#define F (*(Frame *)work)

static void swell(u16 i)
{
    s16 *r=F.ripple[i];
    for (u16 y=0;y<64;y++) r[y]=mul8(wave(y*4),i);
    memcpy(r+64,r,128);
    memcpy(r+128,r,256);
    memcpy(r+256,r,64);
}

void medusa_init(void)
{
    vram(32, film_data.base, sizeof film_data.base);
    cram(0, film_data.palette, 128);
    reg(12,0x89);
    lights_load(1480);
    memset(F.map,0,sizeof F.map);
#if LINK_BLOOM
    F.stage=0;
#endif
    for (u16 i=0;i<9;i++) tint(F.pal[i],film_data.palette,64,i<<1);
    for (u16 i=0;i<12;i++) swell(i);
#if LINK_MEDUSA
    F.other=28;
#endif
    F.bank = 0;
    F.pressure=0;
    F.near=0;
    period = 2;
}

#if LINK_MEDUSA
/* The camera's first frame arrives behind the live polar texture.
   The compressed stream has a row index for this one picture only. */
void medusa_prime(u16 k)
{
    if (k<95) {
        u16 tile=k<43?389+4*k:816+4*(k-43);
        vram(tile*32,film_data.base[tile-1],k==42?96:128);
    } else if (k<141) {
        u16 tile=4*(k-95);
        const u16 *p=(const u16 *)(film_data.stream+4);
        film_detail(p+tile*3,F.detail[tile],4);
        vram(0x8000+tile*32,F.detail[tile],128);
    } else if (k<169) {
        u16 row=k-141;
        const u16 *r=camera_rows+row*3;
        u16 *names=F.map[row];
        film_line(film_data.stream+r[0],names,r[2],film_data.stream+r[1]);
        memset(names+40,0,48);
    } else if (k<197) {
        u16 row=k-169;
        const u16 *names=F.map[row];
        /* Reserve two inks for the cold and warm parts of the animal.
           Strip priority so the vortex hides the camera until it opens. */
        for (u16 i=0;i<40;i++) {
            u16 code=names[i];
            u16 bank=code&0x6000;
            F.filter[i]=(code&0x1fff)|((bank==0x2000 || bank==0x4000)?P3:P2);
        }
        memset(F.filter+40,0,48);
        vram(PLANE_B+128*row,F.filter,128);
    } else if (k<200) {
        u16 i=(k-197)*4;
        vram((1480+i)*32,lights+i,k==199?64:128);
    } else if (k<218) {
        u16 i=(k-200)>>1, j=(k&1)<<5;
        tint(F.pal[i]+j,film_data.palette+j,32,i*2);
    } else if (k<230) swell(k-218);
}

void medusa_expose(u16 level,u16 t)
{
    cram(64,F.pal[level],64);
    vram_step(HSCROLL+2,&F.ripple[11][(t*3)&63],448,4);
}

void medusa_join(void)
{
    static const u16 flat[2]={0};
    set_scan_start(0);
    reg(0,4); reg(10,255); reg(2,0x30); reg(12,0x89);
    vsram(0,flat,4);
    F.bank=256;
    F.pressure=0;
    F.near=0;
    F.other=0;
#if LINK_BLOOM
    F.stage=0;
#endif
    period=2;
}

static void background(void)
{
    u16 k=F.other++;
    u16 tile=k<17 ? 1+24*k : 560+24*(k-17);
    u16 n=k==16?4:k==27?16:24;
    vram(tile*32,film_data.base[tile-1],n*32);
}
#endif

static void bubble(Sprite *s,u16 j,u16 i,u16 t,u16 a)
{
    u16 q=t>>1;
    s16 y = 235-(u8)(i*83+q+(i&1 ? t : q>>1));
    s16 x = 5+((i*179+41)&255)+(wave(t+i*29)>>4)+(i&3)*16;
    spr(s,j,x,y,1480+a+HI+(F.near ? P1 : i&2 ? P0 : P3),0);
}

static void drift(u16 t)
{
    u16 beat=pulse(t);
    u16 j=beat&15;
    u16 q=t>>1;
    for (u16 i=0; i<24; i++) {
        u16 a = (i<6 ? 6+(i%3) : 1+((u8)(q+i*37)<j*3));
        if (i>=6 && (u8)(t+i*59)<8) a=3;
        bubble(F.dust,i,i,t,a);
    }
    sat(F.dust,24);
    u16 edge=t<420 ? t%192 : scene_length-t;
    s16 strength = edge<22 ? 22-edge : 0;
    if (t<12 || t>=scene_length-22)
#if LINK_MEDUSA
        cram(0,F.pal[lo(8,scene_length-lo(scene_length,t+6))],128);
#else
        cram(0,F.pal[lo(8,lo(t,scene_length-lo(scene_length,t+6)))],128);
#endif
    /* A travelling displacement across the cuts reveals a thin sliver
       of dark water at the sides of the incoming shot. */
    if (edge<=24 || F.pressure || solo_level) {
        s16 shift=t*3;
        F.pressure=solo_level && t<720;
        if (F.pressure) {
            u16 force=lo(solo_level,720-t);
            strength=hi(strength,(force*5)>>3);
            shift+=playing_bend(force)>>1;
        }
        vram_step(HSCROLL+2,&F.ripple[strength>>1][shift&63],448,4);
    }
}

#if LINK_BLOOM
/* The window follows the bell in the last camera shot. Each band is
   independent, so the tendrils can sway as the live light emerges. */
static const u8 start_x[10]={16,16,14,13,12,11,11,14,15,15};
static const u8 before[11]={0,2,4,7,11,16,22,28,32,35,38};
#if LINK_OPTICS
static const u16 slot[5]={1232,1424,1496,1728,1648};
static const u8 edge[6]={0,16,23,28,36,38};
#else
static const u16 slot[5]={1232,1360,1504,1728,1648};
static const u8 edge[6]={0,16,24,28,36,38};
#endif

static void gather(u16 stage)
{
    u16 first=5*stage;
    u16 end=lo(38,first+5);
    u16 row=0;
    for (u16 i=first;i<end;i++) {
        while (before[row+1]<=i) row++;
        u16 j=start_x[row]+4*(i-before[row]);
        film_strip(F.map[3+2*row]+j,F.detail,F.piece[i]);
    }
    for (u16 k=0;k<5;k++) {
        u16 i=hi(edge[k],first),e=lo(edge[k+1],end);
        if (e>i) vram((slot[k]+8*(i-edge[k]))<<5,F.piece[i],(e-i)<<8);
    }
}

static void phosphor(u16 t)
{
    u16 stage=F.stage++-1;
    if (stage<8) gather(stage);
    if (stage<7) {
        drift(t);
        cram(0,separation+stage*64,128);
        return;
    }
    if (stage==7) {
        static const u16 flat[2]={0};
        reg(16,0x11); reg(4,6);
        reg(5,0x68); reg(13,0x35);
        vsram(0,flat,4);
        vram_clear(0xd400,1024);
        cram(0,flat,2);
    } else bloom_prime(stage-8);
    u16 u=limit(t-739,0,29);
    s16 cx=159+mul8(15,u*9);
    s16 cy=47+mul8(17,u*9);
    u16 k=0;
    for (u16 row=0;row<10;row++) {
        s16 x=(start_x[row]<<3)+cx-159;
        s16 y=24+row*16+cy-47;
        if (row>=2) x+=mul8(wave(9*u-7*row),mul8(u*9,row-1));
        if (t>=761 && row<2*(t-760)) y=-64;
        for (u16 i=before[row];i<before[row+1];i++) {
            if (i==edge[k+1]) k++;
            spr(F.strip,i,x,y,((t>=761?0:HI)|P3)+slot[k]+8*(i-edge[k]),SHAPE(4,2));
            x+=32;
        }
    }
    u16 count=38+lo(6,(767-t)>>1);
    for (u16 i=0;i<count-38;i++) {
        bubble(F.strip,i+38,i,t,6+i%3);
        F.strip[i+38].tile|=P3;
    }
    F.strip[count-1].link&=0xff00;
    vram(0xd000,F.strip,8*count);
    if (stage==7) vram(SAT,F.strip,8*count);
    u16 level=limit((s16)t-757,0,10);
    if (t<761) {
        tint(F.ink,luminous,16,16-level);
        cram(96,F.ink,32);
    }
    if (level && stage>=19) bloom_seed(cx,cy,level);
}
#endif

void medusa_draw(u16 t)
{
#if LINK_MEDUSA
    if (!t && !F.other) {
        vram(PLANE_B,F.map,sizeof F.map);
        drift(0);
        background();
        return;
    }
#endif
#if LINK_BLOOM
    if (F.stage) { phosphor(t); return; }
#endif
    u16 n = t>>1;
#if LINK_BLOOM
    n=lo(n,367);
#endif
    const u16 *p = (const u16 *)(film_data.stream+film_data.offsets[n]);
    const u16 total = *p++;
    const u16 command_words = *p++>>1;
    u16 a = total > 166 ? 166 : total;
    u16 bank = F.bank;
    F.bank ^= 256;
    u16 dest = 0x8000 + (bank<<5);
    film_detail(p, F.detail, a);
    vram(dest, F.detail, a<<5);
    if (t) drift(t-1);
    slice();
    u16 b = total-a;
    if (b) {
        film_detail(p+a*3, F.detail, b);
        vram(dest+(a<<5), F.detail, b<<5);
    }
    p += total*3;
    film_map(p, F.map[0], 1024+bank,p+command_words);
    vram(PLANE_B, F.map, sizeof F.map);
    /* The middle shot has its own inks. They change with the name table,
       in the same blank as the cut. */
    u16 near=(u16)(n-96)<96;
    if (near!=F.near) {
        F.near=near;
        cram(0,near ? closeup_ink : film_data.palette,128);
    }
    drift(t);
#if LINK_MEDUSA
    if (F.other<28) background();
#endif
#if LINK_BLOOM
    if (t>=732 && !bank) { F.stage=1; period=1; }
#endif
}
