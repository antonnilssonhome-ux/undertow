/* Two counter-rotating textures share a nibble. A different palette
   makes the dominant one continuous through a mirrored quadrant. */
#include "fx.h"

extern const struct {
    u16 map[32][64];
    u8 cascades[98304];
    u16 palette[81][32],lights[15][32];
    s16 current[1248][2];
    u8 streaks[256*32];
} whirl_data;
extern const Plate art_shell;
extern void polar_cast(void *dest,u16 phase);
extern void polar_line(void);

typedef struct {
    u32 image[140][8];
    s16 vertical[320][2];
    Sprite s[64];
    u16 black[32],loading,first;
} Gyre;
#define G (*(Gyre *)(work+40960))
#define SPRAY 560
_Static_assert(40960+sizeof(Gyre)<=sizeof(work),"whirlpool work");

static void surface(s16 offset)
{
    for (s16 i=-32;i<288;i++) {
        G.vertical[i+32][0]=offset+(i>>1)-i;
        G.vertical[i+32][1]=offset+(i>>1)-i;
    }
    memset(G.black,0,64);
}

static void first_line(void)
{
    CTRL16=0x8a00|(((u32)scan_data>>2)&1);
    CTRL32=0x40000010;
    VDP32=*(const u32 *)scan_data;
}

static void first_picture(void)
{
    polar_cast(G.image,0);
    vram(32,G.image,sizeof G.image);
    G.first=1;
}

void maelstrom_init(void)
{
#if LINK_MEDUSA
    reg(4,5);
    vram(0xa000,whirl_data.map,4096);
#else
    vram(PLANE_B,whirl_data.map,4096);
#endif
    paint(&art_shell,PLANE_A);
    vram(SPRAY*32,whirl_data.streaks,sizeof whirl_data.streaks);
    G.loading=32;
    first_picture();
    surface(0);
    set_hint(polar_line);
    set_scan_start(first_line);
    reg(0,0x14);
}

#if LINK_MAELSTROM
typedef struct {
    s16 scan[256][2];
    s16 curl[384][2];
} Drag;
#define D (*(Drag *)(work+36864))
_Static_assert(36864+sizeof(Drag)<=40960,"vortex tables");
static u16 stage,curtain,opened;

void maelstrom_prepare(void)
{
    stage=curtain=opened=0;
    G.loading=G.first=0;
}

static void paired_lines(void)
{
    CTRL16=0x8a01;
    CTRL32=0x40000010;
    VDP32=*(const u32 *)scan_data;
}

/* Centre the area sampled in the upcoming zoom inside 28 rows. The
   remaining four rows in both tables still store city graphics. */
static void rotated(u16 addr,const u16 *table,u16 half)
{
    if (!half) {
        vram(addr,table+25*64,896);
        vram(addr+896,table,896);
    } else vram(addr+1792,table+7*64,1792);
}

u16 maelstrom_pull(u16 t,u16 moving)
{
    if (stage<4) vram_clear(stage*1024,1024);
    else if (stage<8) {
        u16 offset=(stage-4)*1984;
        vram(141*32+offset,art_shell.tiles+offset,1984);
    } else if (stage==8) surface(56);
    else if (stage==9) {
        for (u16 i=0;i<256;i++) {
            D.scan[i][0]=56-(i>>1);
            D.scan[i][1]=16;
        }
    } else if (stage<16) {
        /* Couple both surfaces to a single rolling wave. The city has
           its own phase and a shorter refracted ripple on top. */
        u16 start=(stage-10)<<6;
        for (u16 i=start;i<start+64;i++) {
            D.curl[i][0]=whirl_data.current[i][0];
            D.curl[i][1]=whirl_data.current[i][1]+993+(wave(5*i)>>6);
        }
    }
    stage++;
    if (!moving) return 0;
    if (curtain<4) {
        if (curtain<2) rotated(0xa000,&whirl_data.map[0][0],curtain);
        else vram_clear(PLANE_A+(curtain-2)*1792,1792);
        curtain++;
        return 0;
    }
    if (t<1104) return 0;
    if (t>=1148 && !G.loading) {
        /* Last 48 tiles of the old patterns are clear of both poses. */
        vram(SPRAY*32,whirl_data.streaks,1536);
        G.loading=6;
    } else if (t>=1149 && !G.first) first_picture();
    if (curtain==4) {
        reg(2,0x30);
        set_hint(polar_line);
        set_scan_start(paired_lines);
        reg(0,0x14);
        curtain++;
    }
    u16 phase=((1152-t)*3+(pulse(t)&15))&1023;
    /* Open the iris from the throat outwards by adding just two
       name-table rows. The paired vertical offsets can stay constant. */
    u16 reach=lo(8,1+(((t-1104)*11)>>5));
    while (opened<reach) {
        vram(PLANE_A+128*(13-opened),art_shell.map[(6-opened)&31],128);
        vram(PLANE_A+128*(14+opened),art_shell.map[7+opened],128);
        opened++;
    }
    vram(HSCROLL,D.curl+phase,896);
    raster(D.scan);
    return 1;
}

void maelstrom_join(void)
{
    /* A already runs the glass. Set the interrupt's starting parity
       each field as the centre starts to drift vertically. */
    reg(4,5);
    set_scan_start(first_line);
}
#endif

#if LINK_MEDUSA
typedef struct {
    u32 code[2240];
    u16 stop,k,cleared,old;
    s16 vertical[264][2],swirl[512];
} Lens;
#define L (*(Lens *)(work+28672))
_Static_assert(28672+sizeof(Lens)<=40960,"spiral kernel");
extern const u16 whorl[2240];
extern const u32 polar_image[2240];
extern void polar_open(void *dst,u16 phase,const u16 *order,u16 groups);
extern void medusa_prime(u16 k);
extern void medusa_expose(u16 level,u16 t);

static void enlarge(u16 t)
{
    if (!t) {
        L.k=L.cleared=L.old=0;
        L.stop=0x4e75;
    }
    if (t<24) return;
    u16 k=L.k++;
    if (k<70) memcpy(L.code+32*k,polar_image+32*k,128);
    else if (k<103) {
        u16 j=(k-70)*8;
        for (u16 i=j;i<j+8;i++) {
            L.vertical[i][0]=G.vertical[16+i][0];
            L.vertical[i][1]=0;
        }
    } else if (k<135) {
        u16 j=(k-103)*16;
        for (u16 i=j;i<j+16;i++) L.swirl[i]=whirl_data.current[i][0];
    }
    if (k<230) medusa_prime(k);
}

static void through(u16 t,u16 turn,u16 roll,s16 cy)
{
    if (!L.old) {
        reg(2,0x28); reg(4,7);
        L.old=351;
    }
    polar_open(G.image,turn&63,whorl+70*(L.old-351),7*(t-L.old));
    L.old=t;
    vram(32,G.image,sizeof G.image);
    vram_step(HSCROLL,L.swirl+roll,448,4);
    raster(L.vertical+16+cy);
    if (L.cleared<16) {
        vram_clear(PLANE_A+(L.cleared<<8),256);
        L.cleared++;
    }
    cram(0,whirl_data.palette[76-((t-352)>>2)],64);
    medusa_expose(lo(8,2+((t-352)>>1)),t);
    sat(G.s,0);
}
#endif

static void spray(s16 x,s16 y,u16 turn,u16 strength)
{
    u16 n=0;
    for (u16 i=0;i<7;i++) {
        u16 z=(u8)(turn*5+i*37);
        s16 r=18+((z*z)>>9)+strength;
        u16 a=(u8)(turn*3+i*53+(z>>1));
        u16 code=(SPRAY+((z>>6)<<6)+((a&120)>>1))|((a&128)?HF|VF:0);
        s16 dx=mul8(cosine(a),r),dy=mul8(wave(a),r);
        spr(G.s,n++,x+dx,y+dy,HI|code,SHAPE(2,2));
        spr(G.s,n++,x-dx,y-dy,HI|(code^(HF|VF)),SHAPE(2,2));
    }
    sat(G.s,n);
}

void maelstrom_draw(u16 t)
{
    u16 orbit=t+(product(t,t)>>9);
    u16 turn=orbit;
    u16 sound=pulse(t);
    s16 centre=t*3;
    if (solo_level && t>18 && t<336) {
        s16 force=lo(solo_level,lo(t-18,336-t));
        s16 bend=playing_bend(force);
        turn+=force+(bend>>1);
        centre+=2*force+2*bend;
    }
    u16 roll=(-turn*3+(sound&15))&1023;
    s16 cy=wave(centre)>>4;
#if LINK_MEDUSA
    if (t>=352) { through(t,turn,roll,cy); return; }
    enlarge(t);
#endif
    if (t || !G.first) {
        polar_cast(G.image,turn&63);
        vram(32,G.image,sizeof G.image);
    }
#if LINK_MAELSTROM
    if (G.loading<32) {
        /* The first texture was drawn in the last city pose. Spend
           its vacant upload slot on twelve packets of spray. The
           remaining fourteen fit before the entrance on PAL too. */
        u16 offset=G.loading<<8;
        u16 packets=t?1:12;
        G.loading+=packets;
        vram(SPRAY*32+offset,whirl_data.streaks+offset,packets<<8);
    }
#endif
    vram(HSCROLL,whirl_data.current+roll,896);
    raster(G.vertical+32+cy);
    u16 i=((t>>2)+(sound>>6))&63;
    if (t>344) i=80-lo((t-344)>>1,16);
    cram(0,whirl_data.palette[i],64);
    cram(64,t>=372 ? G.black:whirl_data.lights[turn%15],64);
    if (t>=18 && t<372)
        /* Droplets keep their own momentum if the bend brakes the funnel. */
        spray(152+whirl_data.current[roll+112+cy][1],104+cy,orbit,sound>>4);
    else sat(G.s,0);
}
