/* The two halves of the glass braid use the same material. An opaque
   thread travels on plane A, a 1:1 pair of light operators in sprites.
   A single new ink per line appears at three different intensities. */
#include "fx.h"

extern const Plate art_oracle,art_prism;
extern const u8 ink_start[],ink_end[];
extern void ink_reset(void);
extern u16 hint_vector[24];
typedef struct {
    u8 tiles[36*32];
    u16 name[4][9];
} Cel;
extern const struct {
    u8 shader[192*32];
    u16 spectrum[512];
    Cel pose[8];
    u8 lens[128*32];
    u8 controls[768][12],sine[16][256];
    u16 addr[64][32];
} prism_data;
extern void glass_trace(void *image,const void *score,const u8 *angles,
                        const void *sine,const void *offsets);

typedef struct { u16 age,x,y; } Pearl;
typedef struct {
    Sprite s[80];
    s16 scroll[224][2];
    s16 vertical[2];
    u16 pose;
    u8 angles[4],lamp;
    u32 emission[256];
    Pearl rising[6];
    u8 live[4];
} Oracle;
#define O (*(Oracle *)work)
#define AIR 1386
#define LENS 1392
#define TRACE 1408
#define DEW 1520
#define LUNAR (DEW+10)

static const u32 globe[4][8]={
    {0x00000003,0x0000333c,0x000575cb,0x00577750,0x03777770,0x03777770,0x03577750,0x3cb05000},
    {0x3cb00000,0x03c00000,0x03c00000,0x03cc0000,0x00322000,0x0003222b,0x00003332,0x00000003},
    {0x30000000,0xc3330000,0xbccc3000,0x000c2300,0x00002230,0x00000230,0x00000230,0x00000b23},
    {0x00000b73,0x00000730,0x00000730,0x00007730,0x00077300,0xb7773000,0x73330000,0x30000000}
};

static const u32 pearl[5][8]={
    {0,0,0,0x00070000,0x000c0000,0,0,0},
    {0,0,0x000ca000,0x00700200,0x00a00500,0x00062000,0,0},
    {0,0x0006da00,0x007000a0,0x0c000060,0x0a0000d0,0x00600500,0x000a7000,0},
    {0x000dd000,0x00700a00,0x07200060,0xc5000006,0xa000000d,0x06000c70,0x00a05700,0x0006a000},
    {0x00aca600,0x077000d0,0x57000006,0xd0000009,0x6000000d,0x90000507,0x0a000770,0x00a5c600}
};

static void siren_start(void)
{
    O.pose=0;
    O.lamp=255;
    memset(O.rising,0,sizeof O.rising);
    for (u16 i=0;i<4;i++) O.angles[i]=i<<6;
    memcpy(hint_vector,ink_start,ink_end-ink_start);
    set_scan_start(ink_reset);
    reg(0,0x14);
}

static void particles(void)
{
    vram(AIR*32,pearl,sizeof pearl);
    lights_load(DEW);
    vram(LUNAR*32,globe,sizeof globe);
}

#if LINK_SIREN
static void braid_end(void)
{
    vram(1440*32,art_prism.tiles+90*32,52*32);
}
#endif

void siren_init(void)
{
    reg(12,0x89);
    paint(&art_oracle,PLANE_B);
#if LINK_SIREN
    vram(1190*32,art_prism.tiles,90*32);
    braid_end();
    vram(PLANE_A,art_prism.map,4096);
#else
    paint(&art_prism,PLANE_A);
#endif
    cram(0,art_oracle.palette,128);
    vram(0xd000,prism_data.shader,4096);
    vram(0xf800,prism_data.shader+4096,2048);
    particles();
    siren_start();
}

#if LINK_SIREN
#include "eyelight.h"
extern void iris_lines(void *v,void *h,s32 q,s32 dq,u32 pan,s16 height);

typedef struct {
    s16 line[2][257][2],h[224][2];
    Sprite star;
    u16 page;
} Close;
#define E (*(Close *)work)

static void face_span(u16 first,u16 count)
{
    vram(first*32,art_oracle.tiles+(first-1)*32,count*32);
}

/* A moving ellipse isolates the pupil in the closeup. As the lid
   advances, every tile it retires becomes storage for the wide shot. */
void siren_focus(u16 t,const u16 *color)
{
    static const u16 flat[4]={0};
    static const u16 ice[16]={
        0,MD_RGB(0,0,1),MD_RGB(0,0,2),MD_RGB(0,1,2),
        MD_RGB(1,1,3),MD_RGB(1,1,4),MD_RGB(1,2,4),MD_RGB(1,2,5),
        MD_RGB(1,3,6),MD_RGB(2,4,6),MD_RGB(2,5,7),MD_RGB(2,6,7),
        MD_RGB(2,7,7),MD_RGB(4,7,7),MD_RGB(6,7,7),MD_RGB(7,7,7)
    };
    u16 stage=iris_phase[t-364];
    switch(stage) {
    case 0:
        E.page=0;
        reg(11,0); reg(12,0x81); reg(2,0x38);
        vsram(0,flat,4);
        vram(HSCROLL,flat,4);
        vram(1504*32,iris_glint,sizeof iris_glint);
        cram(0,color,64); cram(64,ice,32);
        vram(PLANE_A,iris_map,sizeof iris_map);
        vram(1332*32,iris_material,sizeof iris_material);
        break;
    case 1:
        face_span(1,104);
        face_span(981,53);
        break;
    case 2:
        face_span(1034,156);
        break;
    case 3:
        vram(1190*32,art_prism.tiles,90*32);
        vram(0xf800,prism_data.shader+4096,2048);
        break;
    case 4:
        vram(0xd000,prism_data.shader,4096);
        particles();
        break;
    case 5:
        reg(2,0x30); reg(11,3);
        stream_lines();
        break;
    case 13:
        set_scan_start(0);
        reg(0,4); reg(10,255); reg(11,0); reg(16,0);
        reg(2,0x28); reg(4,5); reg(7,33);
        vram_clear(0xa000,2048);
        break;
    case 14:
        /* Retire the last 52 patterns while the iris glint is still
           alone on screen. Leave the downbeat clear for the FM chord. */
        vram(PLANE_B,art_oracle.map,4096);
        braid_end();
        break;
    case 15: vram(PLANE_A,art_prism.map,4096); break;
    }
    if (t>=370 && t<380) {
        u16 j=t-370;
        s16 cx=160-(product(j,j)>>2),cy=112-((product(j,j)*5)>>3);
        s16 r=iris_r[j];
        s32 q=product(r,r)-product(cy,cy)*4;
        s16 dq=(cy<<3)-4;
        s16 (*v)[2]=E.line[E.page];
        E.page^=1;
        iris_lines(v,E.h,q,dq,((u32)(cx-256)<<16)|(u16)(cx-160),112-cy);
        vram(HSCROLL,E.h,sizeof E.h);
        raster(v);
    }
    if (t>=380) {
        spr(&E.star,0,119,31+(383-t)*2,HI|P2|1504,SHAPE(4,4));
        sat(&E.star,1);
    }
    if (stage>=5 && stage<=15) {
        for (u16 j=iris_at[stage-5];j<iris_at[stage-4];j+=2)
            face_span(iris_tasks[j],iris_tasks[j+1]);
    }
    if (t<380) {
        /* The bearing comes to rest. A single catchlight follows the
           inside of the iris, then travels with it to the wider shot. */
        u16 j=t>370?t-370:0;
        s16 cx=160-(product(j,j)>>2),cy=112-((product(j,j)*5)>>3);
        u16 phase=100+5*(t-364);
        u16 radius=t<371?36:4*(379-t);
        spr(&E.star,0,cx-16+mul8(cosine(phase),radius),
            cy-16+mul8(wave(phase),radius>>1),HI|P2|1504,SHAPE(4,4));
        sat(&E.star,1);
    }
}

void siren_join(void)
{
    reg(2,0x30); reg(4,7); reg(16,1); reg(7,0); reg(11,3);
    reg(12,0x89);
    cram(0,art_oracle.palette,128);
    siren_start();
}
#endif

static u16 braid(u16 n,s16 x,u16 phase)
{
    for (u16 i=0;i<8;i++) {
        u16 j=(i+(phase>>5))&7;
        s16 y=(i<<5)-(phase&31);
        u16 a=HI|P3|(1664+(j<<4)),b=HI|P3|(1984+(j<<3));
        spr(O.s,n++,8+x,y,a,SHAPE(4,4));
        spr(O.s,n++,40+x,y,b,SHAPE(2,4));
        j=(j+2)&7;
        a=HI|P3|HF|(1664+(j<<4));
        b=HI|P3|HF|(1984+(j<<3));
        spr(O.s,n++,296+x,y,a,SHAPE(4,4));
        spr(O.s,n++,280+x,y,b,SHAPE(2,4));
    }
    return n;
}

static void eyelid(u16 t)
{
    u16 pose=t<84?0:t<196?6:t<369?0:t<535?7:0;
    u16 d=mag(t-192);
    d=lo(d,mag(t-370));
    d=lo(d,mag(t-615));
    if (t>=615 && t<683) d=0;
    if (t>=683) d=lo(d,(t-683)>>1);
    if (d<15) pose=5-lo(d>>1,4);
    if (pose!=O.pose) {
        const Cel *c=prism_data.pose+pose;
        vram(1350*32,c->tiles,sizeof c->tiles);
        for (u16 i=0;i<4;i++) vram(PLANE_B+128*(i+5)+30,c->name[i],18);
        O.pose=pose;
    }
}

static u16 signal(u16 n,u16 t,s16 x,s16 y,u16 level)
{
    /* A high priority operator disc and a trace of the four FM partials.
       Two upper quadrants are drawn. Flip both axes for the lower half. */
    s16 cx=x+235,cy=111-y;
    u16 lamp=lo(level>>1,7);
    if (lamp!=O.lamp) {
        O.lamp=lamp;
        vram(LENS*32,prism_data.lens+((u16)lamp<<9),512);
    }
    spr(O.s,n++,cx-16,cy-16,HI|P3|LENS,SHAPE(4,4));
    const u8 *frequency=prism_data.controls[t];
    for (u16 i=0;i<4;i++) O.angles[i]+=frequency[4+i];
    if (solo_level && t<704) {
        /* Offset the partials in opposite directions. Their free
           running phases stay intact after a player releases B. */
        u16 force=lo(solo_level,704-t);
        s16 note=2*force+playing_bend(force);
        O.live[0]=O.angles[0]+note;
        O.live[1]=O.angles[1]-note;
        O.live[2]=O.angles[2]+2*note;
        O.live[3]=O.angles[3]-2*note;
        glass_trace(O.emission,frequency,O.live,prism_data.sine,prism_data.addr);
    } else glass_trace(O.emission,frequency,O.angles,prism_data.sine,prism_data.addr);
    vram(TRACE*32,O.emission,sizeof O.emission);
    spr(O.s,n++,cx-32,cy-32,HI|P2|TRACE,SHAPE(4,4));
    spr(O.s,n++,cx,cy-32,HI|P2|(TRACE+16),SHAPE(4,4));
    spr(O.s,n++,cx,cy,HI|P2|TRACE|HF|VF,SHAPE(4,4));
    spr(O.s,n++,cx-32,cy,HI|P2|(TRACE+16)|HF|VF,SHAPE(4,4));
    if (O.pose<2 || O.pose>5) {
        s16 iris=x+143+(O.pose==6?3:O.pose==7?-2:0);
        spr(O.s,n++,iris-3,56-y,HI|P3|(DEW+(level>10?5:3)),0);
    }
    return n;
}

static u16 mist(u16 n,u16 t)
{
    u16 p=t;
    for (u16 i=0;i<21;i++) {
        s16 x=34+((i*57+23)&255)+(wave(t+i*29)>>4);
        s16 y=234-(u8)(p+i*61);
        u16 tile=DEW+(i<8?6+(i&3):i<14?3:1);
        spr(O.s,n++,x,y,HI|P3|tile,0);
        if (i==6) p=t>>1;
        if (i==12) p=t>>2;
    }
    return n;
}

static u16 breath(u16 n,u16 t,s16 x,s16 y)
{
    /* The lips move with plane B. A short jet, then buoyancy takes over.
       Keep the front pair together until the next bell separates them. */
    static const u8 launch[]={0,4,9,13,22,25};
    static const u8 size[]={4,1,2,3,2,1};
    for (u16 i=0;i<6;i++) {
        u16 age=t-624-launch[i];
        if (age>=112) continue;
        /* Sum the changing velocity. Every step costs only short
           instructions so the first palette write stays in HBlank. */
        Pearl *p=O.rising+i;
        while (p->age<age) {
            u16 a=p->age++;
            p->y+=2*a+1;
            if (a<18) p->x+=35-2*a;
        }
        s16 dx=(p->x>>4)+(i==3?6:i&1?-4:0);
        s16 dy=(age>>1)+(p->y>>7);
        s16 u=wave(age*3+(i<<5));
        s16 drift=age>=16?u>>5:
            ((age&2?u:0)+(age&4?2*u:0)+(age&8?4*u:0))>>8;
        if (!i && age>9)
            spr(O.s,n++,58+x-dx+drift,114-y-dy,HI|P2|LUNAR,SHAPE(2,2));
        else {
            u16 tile=age<2?0:age<5?1:size[i];
            spr(O.s,n++,62+x-dx+drift,118-y-dy,HI|P2|(AIR+tile),0);
        }
    }
    return n;
}

#if LINK_TRENCH
#include "sonar.h"
extern void trench_prime(u16 stage);
extern void sonar_cast(void *scroll,const u8 *control,const u8 *ph,
                       const void *sine,s16 power,s16 left,s16 right);
typedef struct {
    u8 freq[12],angles[4];
    u16 stage;
    s16 scroll[224][2];
} Echo;
#define P (*(Echo *)(work+28672))

static void resonate(void *lines,u16 t,s16 power,s16 left,s16 right)
{
    const u8 *f=prism_data.controls[t==731?730:lo(t,760)];
    for (u16 i=0;i<4;i++) {
        P.freq[i]=f[i]>>1;
        P.freq[i+8]=f[i+8];
    }
    sonar_cast(lines,P.freq,P.angles,prism_data.sine,power,left,right);
}

static void sonar(u16 t)
{
    if (t==738) {
        static const u16 flat[4]={0};
        static const u16 phase[2]={0,128};
        P.stage=0;
        reg(12,0x81);
        reg(16,0);
        reg(2,0x28); reg(4,5);
        vsram(0,phase,4);
        vram(SAT,flat,8);
        vram(0xa000,coil_map,sizeof coil_map);
        vram(0xa800,coil_tiles,sizeof coil_tiles);
    }
    u16 k=t-738;
    const u8 *f=prism_data.controls[lo(t,760)];
    for (u16 i=0;i<4;i++) P.angles[i]+=f[i+4];
    s16 spread=cosine(4*k)>>2;
    s16 power=48+(wave(k*5)>>3);
    resonate(P.scroll,t,power,32+spread,32-spread);
    vram(HSCROLL,P.scroll,sizeof P.scroll);
    cram(0,coil_ink+(k<<6),128);
    trench_prime(P.stage++);
}
#endif

void siren_draw(u16 t)
{
#if LINK_TRENCH
    if (t>=738) { sonar(t); return; }
#endif
    u16 music=pulse(t);
    u16 level=hi(music&15,music>>4);
    u16 phase=(u8)(t+(t>384?(t-384)>>1:0));
    u16 ink=t>>1;
    if (solo_level && t<704) {
        u16 force=lo(solo_level,704-t);
        s16 bend=playing_bend(force);
        phase=(u8)(phase+force+2*bend);
        ink+=force*3-bend;
        level=hi(level,force>>1);
    }
    s16 dx=-8+(wave(t)>>5);
    s16 x=-8+((wave(t>>1)+wave((t>>2)+120))>>6);
    s16 y=8+((cosine(t)+wave(t>>1))>>6);
    O.vertical[0]=phase;
    O.vertical[1]=y;
    for (u16 i=0;i<224;i++) {
        O.scroll[i][0]=dx;
        O.scroll[i][1]=x;
    }
    eyelid(t);
    u16 n=signal(0,t,x,y,level);
#if LINK_TRENCH
    if (t==720) {
        set_scan_start(0);
        reg(0,4); reg(10,255);
        cram(0,coil_shift,128);
    }
    if (t>=722) {
        u16 j=t-722;
        for (u16 i=0;i<4;i++) P.angles[i]=O.angles[i];
        resonate(O.scroll,t,1+((j*j)>>3),dx,x);
        cram(0,coil_shift+((u16)(j*9/15)<<6),128);
    }
#endif
    if (t>=624) n=breath(n,t,x,y);
    n=mist(n,t);
    n=braid(n,dx,phase);
    sat(O.s,n);
    vram(HSCROLL,O.scroll,sizeof O.scroll);
    vsram(0,O.vertical,sizeof O.vertical);
    raster(prism_data.spectrum+(ink&255));
}
