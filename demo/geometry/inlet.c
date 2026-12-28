/* The final ring of the surface flight looks into the submerged city.
   The rim itself still uses the per-scanline gate projection. */
#if LINK_GEOMETRY
#include "inlet.h"
#include "fx/fx.h"

extern const Plate art_bay;
extern const u16 dive_pal[17][64];
extern const u8 ray_city[],ray_sprites[];
extern const u16 ray_grades[17*4][64];
extern void ray_scroll(u16 *to,u16 pan,u16 horizon,u16 tick);
extern void inlet_lines(void *v,void *h,s16 pan,const s16 *ripples);
extern void inlet_current(void *h,s16 pan,u16 phase);
extern u16 inlet_widen(u16 *sky,const u16 *city,u16 *edges,const void *v,void *h);

typedef struct { u16 count,y[20]; } Corrections;
typedef struct {
    u16 surface[32][64],city[32][64];
    u16 line[320];
    u16 edges[29][2];
    Corrections changed[2];
    u16 strip,packet,offset,exit,next;
} Passage;
#define D (*(Passage *)(work+INLET_BASE))
#define SKY ((u16 (*)[64])work)
#define CITY_MAP (ray_city+831*32)
_Static_assert(INLET_BASE+sizeof(Passage)<=HARBOR_BASE, "inlet overlaps flight");

void inlet_init(void)
{
    D.strip=D.packet=D.offset=D.exit=0;
    D.changed[0].count=D.changed[1].count=D.next=0;
    memset(D.edges,0,sizeof D.edges);
}

/* The water has already turned into a reflection. Its former patterns
   can carry the city tiles whose normal slots still draw the ring. */
static void compose(u16 strip)
{
    if (strip<128) {
        const u16 *src=(const u16 *)CITY_MAP+strip*16;
        u16 *dst=D.city[strip>>2]+(strip&3)*16;
        for (u16 i=0;i<16;i++) {
            u16 cell=*src++;
            u16 tile=cell&2047;
            if ((u16)(tile-870)<143) tile-=870-435;
            if ((u16)(tile-1652)<8) tile-=1652-578;
            *dst++=P2|(cell&(HF|VF))|tile;
        }
    } else {
        u16 y=(strip>>1)&31;
        u16 x=(strip&1)<<5;
        u16 flip=y>=14?VF:0;
        const u16 *src=art_bay.map[flip?(29-y)&15:y+2]+x;
        u16 *dst=D.surface[y]+x;
        u16 *copy=SKY[y]+x;
        for (u16 i=0;i<32;i++) *copy++=*dst++=*src++^flip;
    }
}

void inlet_build(u16 t)
{
    if (D.strip<192) compose(D.strip++);
    if (t<632) return;
    /* Each group starts only after the last sprite using it has gone.
       The live upper sky, gate surface and DMA tables stay untouched. */
    typedef struct { u16 t,tile,count; const void *data; } Strip;
    static const Strip parts[]={
        {632,1664,128,ray_sprites},{632,1984,64,art_bay.map},
        {632,609,261,ray_city},{632,435,143,ray_city+261*32},
        {632,578,8,ray_city+807*32},{632,INLET_LIGHTS,10,lights},
        {632,1940,12,ray_city+815*32},{632,1980,4,ray_city+827*32},
        {632,0xe800/32,64,D.surface[16]},
        {721,1460,76,ray_city+731*32},{723,1013,70,ray_city+404*32},
        {726,1083,18,ray_city+474*32},{728,1101,9,ray_city+492*32},
        {730,1110,25,ray_city+501*32},{732,1135,25,ray_city+526*32},
        {733,1160,25,ray_city+551*32},{734,1185,25,ray_city+576*32},
        {735,1210,25,ray_city+601*32},{736,1396,8,ray_city+671*32},
        {738,1235,25,ray_city+626*32},{739,1260,20,ray_city+651*32},
        {741,0xe000/32,64,D.surface[0]},{744,1408,52,ray_city+679*32},
        {65535,0,0,0}
    };
    const Strip *s=parts+D.packet;
    if (t<s->t) return;
    u16 offset=D.offset;
    u16 n=lo(s->count-offset,t<721?24:t<741?38:64);
    vram((s->tile+offset)*32,(const u8 *)s->data+offset*32,n*32);
    D.offset=offset+n;
    if (D.offset==s->count) {
        D.offset=0;
        D.packet++;
    }
}

/* A curved pole can enter and leave the same eight-pixel strip.
   The line interrupt can sample the original sky or either of two
   short extra apertures without interrupting the rolling water. */
static void poles(u16 mask,s16 v[][2],s16 h[][2],Corrections *changed)
{
    u16 count=0, spare=30;
    while (mask) {
        u16 row=mask&31;
        mask>>=5;
        const u16 *edge=D.edges[row-1];
        u16 half=(edge[1]-edge[0])*2;
        u16 end=lo(row*8-4,224);
        s16 inset=0,bias=0;
        for (u16 y=hi(row*8,12)-12;y<end;y++) {
            u16 w=y+v[y][0];
            if (w>=half) continue;
            if (w<23) v[y][1]=y<100?412:611-2*y;
            else {
                if (!inset) {
                    u16 small=half<=32 ? 20:28;
                    u16 left=(260+h[y][0]-h[y][1]-small)>>3;
                    bias=256-8*left-small;
                    inset=12+(spare-row)*8;
                    memcpy(D.surface[spare],SKY[row],128);
                    memcpy(D.surface[spare]+left,D.city[row]+left,small>>1);
                    spare++;
                }
                v[y][1]=inset;
                h[y][1]=h[y][0]+bias;
            }
            changed->y[count++]=y;
        }
    }
    changed->count=count;
    if (spare>30) vram(PLANE_B+30*128,D.surface[30],(spare-30)*128);
}

void inlet_open(u16 t,s16 v[][2],s16 h[][2],s16 pan,const s16 *ripples,u16 radius)
{
    if (t<744) {
        inlet_lines(v,h,pan-96,ripples);
        return;
    }
    Corrections *changed=D.changed+D.next;
    D.next^=1;
    for (u16 i=0;i<changed->count;i++) v[changed->y[i]][1]=12;
    changed->count=0;
    inlet_current(h,pan-112,(u8)t);
    if (t<760) {
        u16 mask=inlet_widen(D.surface[0],D.city[0],D.edges[0],v,h);
        if (mask) poles(mask,v,h,changed);
        u16 span=lo((radius+7)>>3,13);
        u16 first=13-span;
        u16 end=span==13?30:15+span;
        vram(PLANE_B+first*128,D.surface[first],(end-first)*128);
    } else vram(PLANE_B,D.city,4096);
    /* Each complete palette step lands on both region clocks. */
    if (t==744) cram(64,ray_grades[1]+16,32);
    if (t<=756 && !(t%3)) {
        const u16 *palette=dive_pal[div_u(t-708,3)];
        cram(0,palette,64);
        cram(96,palette+48,32);
    }
}

/* Cross the lip. The final flight fields now have no line interrupt,
   leaving their active time for the ray's first polygon pass. */
void inlet_leave(u16 t)
{
    static const u16 level[2]={0,10};
    u16 n=D.exit++;
    switch(n) {
    case 0:
        set_scan_start(0);
        reg(0,4);
        reg(10,255);
        reg(16,1);
        vram_clear(PLANE_A,4096);
        vram_clear_step(HSCROLL,448,4);
        vsram(0,level,4);
        break;
    case 1:
        vram(870*32,ray_city+261*32,143*32);
        vram(1652*32,ray_city+807*32,8*32);
        break;
    case 2:
        vram(PLANE_B,CITY_MAP,4096);
        cram(0,ray_grades[0],128);
        break;
    case 3:
        /* The four rows below the picture hold city patterns, except
           for the two that the sliding hull can uncover. */
        vram_clear(0xa000,3584+128);
        vram_clear(0xaf80,128);
        break;
    case 4:
        vram(0xf800,ray_sprites+4096,2048);
        break;
    }
    if (n && n<=4) geometry_prefetch(n-1);
    ray_scroll(D.line,1024-112,10,t);
    vram_step(HSCROLL+2,D.line,448,4);
}
#endif
