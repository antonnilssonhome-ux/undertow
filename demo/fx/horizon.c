/* Mirror two planes through the same changing surface. No reflection
   patterns exist in ROM. A crest lifts one row and pulls it sideways. */
#include "fx.h"

extern const Plate art_horizon, art_wordmark;
extern const u8 wing_patterns[36*32];
extern void water_irq(void);
extern void tide_gather(u8 *profile,void *dst,const s16 *cur,s16 *back,u16 fade);
extern const u16 afterglow[25][64];
extern void title_flash(const u16 *src,u16 *dest,u16 level);
extern void water_lines(s16 *h, s16 *v, const s16 *deep, const s16 *surface,
                        s16 sky_x, s16 type_x, s16 type_y);
#if LINK_FLIGHT
extern void flight_prepare(u16 t);
extern void flight_halo(u16 t);
#endif

typedef struct {
    s16 vertical[2][224][2];
    s16 horizontal[224][2];
    s16 phase[512];
    u16 palette[64];
    Sprite s[80];
    u16 page;
    s16 surface[2][50];
    u8 profile[202],light[36*32];
    u16 last_note,last_tune;
} Cove;
#define C (*(Cove *)work)
#define SPARK 1100
#define WINGS 1110
#define SUN 1150
#define TIDE 1170
#if LINK_FLIGHT
_Static_assert(sizeof(Cove)<=6144,"launch storage overlaps the sunset");
#define LIFT 594
#else
#define LIFT 694
#endif
static const u32 swash[][8]={
    {0,0,0,0x000bbb00,0,0,0,0},
    {0,0,0,0x00ba9ab0,0,0,0,0},
    {0,0,0x000ee000,0xba9999ab,0,0,0,0},
    {0,0,0,0x0eeeeeee,0,0,0,0},
    {0,0,0x00000bb0,0xeeee0000,0,0,0,0},
    {0,0,0,0x0ba9999a,0,0x000000ee,0,0},
    {0,0,0,0x99aabb00,0,0xeee00000,0,0},
};
static void start_tide(void)
{
    CTRL32=0x8c818a3f;
    CTRL32=0x40000010;
    VDP32=*(const u32 *)scan_data;
}

void horizon_extra(void)
{
    lights_load(SPARK);
    vram(WINGS*32,wing_patterns,sizeof wing_patterns);
    vram(SUN*32,swash,sizeof swash);
}

#if LINK_HORIZON
extern void eclipse_setup(u16 landing);
extern void eclipse_draw(u16 age);
static u16 sunrise;

void horizon_join(void)
{
    sunrise=1;
    C.page=0;
}

s16 *dawn_tide(void)
{
    memcpy(C.phase,sin256,512);
    memcpy(C.phase+256,sin256,512);
    return C.phase;
}

static void after_dawn(void)
{
    set_hint(water_irq);
    set_scan_start(start_tide);
    start_tide();
}
#endif

void horizon_init(void)
{
    paint(&art_horizon,PLANE_B);
    paint(&art_wordmark,PLANE_A);
    horizon_extra();
#if LINK_HORIZON
    eclipse_setup(0);
    horizon_join();
#else
    C.page=0;
    memcpy(C.phase,sin256,512);
    memcpy(C.phase+256,sin256,512);
    set_hint(water_irq);
    set_scan_start(start_tide);
    reg(0,0x14);
#endif
}

static u16 sea_lights(u16 n,u16 sun,s16 t,s16 pan,u16 glimmer,u16 count)
{
    for (u16 i=0;i<count;i++) {
        u16 b=(u8)(t*5+i*113);
        s16 y=134+(i*i>>4)+((wave(t*3+i*37)+256)>>7);
        s16 x=154+pan+mul8(wave(i*113+t*2),24+(i>>1));
        u16 a=b<32+glimmer ? 5 : b<96 ? 3 : b<130 ? 2 : b<186 ? 1:0;
        if (b>=217) continue;
        spr(C.s,n++,x,y,HI|P3|(sun+a),a>=3?SHAPE(2,1):0);
    }
    return n;
}

/* A circular wave has only one independent spatial coordinate. Drive
   the centre with the melody, evolve the height and velocity and use
   their current values to write the glint into the reflected sky.
   The VDP supplies three quadrants by flipping the other one. */
static u16 wake(u16 n,u16 t,s16 pan)
{
    if (t<30 || t>=542) return n;
    u16 tune=pulse(t);
    u16 note=lead_input;
    if (t==30) {
        memset(C.surface,0,sizeof C.surface);
        memset(C.profile,0,sizeof C.profile);
        C.last_tune=C.last_note=0;
        return n;
    }
    s16 *cur=C.surface[C.page],*back=C.surface[C.page^1];
    u16 energy=(tune>>4);
    u16 hit=energy>(C.last_tune>>4)+2 ? energy*36:0;
    if ((tune&15)>(C.last_tune&15)+3) hit+=(tune&15)*24;
    if (t==31 || t==312) hit=600;
    if (note && note!=C.last_note && t<498) hit+=480;
    C.last_tune=tune;
    C.last_note=note;
    cur[0]=hi(t<510?lo(hit,820):0,back[0]>>1);
    tide_gather(C.profile,C.light,cur,back+1,t>514?(t-514)*16:0);
    vram(TIDE*32,C.light,sizeof C.light);
    for (u16 i=0;i<3;i++) {
        u16 tile=HI|P3|(TIDE+12*i);
        s16 left=128+pan-i*32,right=160+pan+i*32;
        spr(C.s,n++,left,160,tile|HF|VF,SHAPE(4,3));
        spr(C.s,n++,right,160,tile|VF,SHAPE(4,3));
        spr(C.s,n++,left,184,tile|HF,SHAPE(4,3));
        spr(C.s,n++,right,184,tile,SHAPE(4,3));
    }
    return n;
}

static void glints(u16 t, s16 pan, u16 glimmer)
{
    u16 n=0;
    u16 spark=SPARK, sun=SUN;
#if LINK_FLIGHT
    if (t>=576) { spark=1523; sun=1529; }
#endif
    static const u16 stars[][2]={{17,4},{37,9},{44,32},{87,22},{107,12},{155,8},
                               {181,8},{220,21},{260,32},{272,12},{246,7},{83,12}};
    for (u16 i=0;i<12;i++) {
        u16 p=(u8)(i*67+t*2);
        if (p>97) continue;
        u16 a=5-(mag(p-48)>>3);
        if (a>5) continue;
        spr(C.s,n++,stars[i][0]+pan-3,stars[i][1]-3,HI|P3|(spark+a),0);
    }
    u16 sky=t<52 ? 27-(lo(22,hi(t,30)-30)>>1) : t<542 ? 16 : lo(27,16+((t-542)>>1));
    n=sea_lights(n,sun,t,pan,glimmer,sky);
    if (t>40 && t<328) {
        for (u16 i=0;i<7;i++) {
            u16 scale=i==0 ? 2 : i<4 ? 1:0;
            s16 px=396+pan+mag((s16)i*2-5)*7-i*4-(t+t/2);
            s16 py=89+((s16)i*5)+mul8(wave(t+i*11),6);
            u16 flap=(wave(t*4+i*62)+256)>>7;
            if (flap>3) flap=3;
            u16 tile=WINGS+(scale==0?flap:scale==1?4+flap*2:12+flap*6);
            u16 size=scale==0?0:scale==1?SHAPE(2,1):SHAPE(3,2);
            if (px<-24 || px>319) continue;
            spr(C.s,n++,px,py,HI|P3|tile,size);
            spr(C.s,n++,px+(wave(t*5+i*18)>>6),135+(132-py)*2/3,P3|VF|tile,size);
        }
    }
    if (t>35 && t<340) {
        u16 dt=t-36;
        u16 age=dt%96;
        s16 x=344-age*4;
        if (dt>=96 && dt<192) x=320-x;
        for (u16 i=0;i<15 && i<age;i++) {
            s16 px=x+(dt>=96 && dt<192 ? -i*4:i*4);
            s16 py=(age-i)*3/4+5;
            if (px<-7 || px>319) continue;
            spr(C.s,n++,px,py,HI|P3|(spark+(i==0?5:i<4?3:i<10?2:1)),0);
        }
    }
    if (t>=370) {
        s16 x=(t-370)*3%436-56;
        if (x>=0 && x<320) {
            spr(C.s,n++,x,36,HI|P3|(spark+5),0);
            spr(C.s,n++,303-x,70,HI|P3|(spark+4),0);
        }
    }
    n=wake(n,t,pan);
    sat(C.s,n);
}

#if LINK_HORIZON
void dawn_sparks(u16 age,s16 centre)
{
    u16 n=sea_lights(0,SUN,age-48,centre-159,0,lo(age-15,27));
    sat(C.s,n);
}
#endif

void horizon_draw(u16 t)
{
#if LINK_HORIZON
    if (t<30) { eclipse_draw(t+48); return; }
    if (sunrise) {
        reg(2,0x30);
        set_scan_start(after_dawn);
        sunrise=0;
    }
#endif
    u16 tune=pulse(t);
#if LINK_FLIGHT
    if (t>=660) {
        flight_halo(t);
        return;
    }
    if (t>=390) flight_prepare(t);
    if (t==570) {
        vram(1523*32,lights,6*32);
        vram(1529*32,swash,sizeof swash);
    }
#endif
    u16 hit=tune>>4;
    s16 pan=wave(t>>1)>>5;
    s16 pan_a=wave(t>>2)>>7;
    s16 title_top=30+(wave(t*2)>>7);
    u16 pressure=t>30 && t<568?lo(solo_level,lo(t-30,568-t)):0;
    s16 swell=t;
    if (pressure) {
        s16 note=playing_bend(pressure);
        /* There are 32 overscan pixels on each side. The two
           surface waves can borrow twelve in either direction. */
        pan=limit(pan+pressure/4+(note>>1),-20,20);
        title_top-=pressure/4+(note>>2);
        swell+=pressure+note;
    }
    s16 pan_b=-32+pan;
    s16 height=title_top;
    if (t<288) height=-80;
    else if (t<384) {
        s16 dt=384-t;
        height+=(dt*dt)>>6;
    }
    if (t>=LIFT) height-=(t-LIFT)*(t-LIFT)>>5;
    s16 (*v)[2] = C.vertical[C.page];
    C.page ^= 1;
    v[0][0]=-height;
    v[0][1]=0;
    for (u16 i=128;i<136;i++) { v[i][0]=-height; v[i][1]=0; }
    u16 distort=t>=288&&t<384 ? (384-t)/3 : t>=LIFT ? (t-LIFT) : 0;
    u32 hold=((u32)(u16)pan_a<<16)|(u16)pan_b;
    u32 *out=(u32 *)C.horizontal;
    for (u16 i=0;i<136;i++) *out++=hold;
    if (distort) for (s16 i=limit(height,0,136);i<height+64 && i<136;i++) {
        C.horizontal[i][0]+=mul8(wave((i<<2)+t*5),distort);
    }
    water_lines(C.horizontal[136],v[136],C.phase+(u8)(swell*3),
                C.phase+(u8)(-swell*7),pan_b,pan_a,-height);
    vram(HSCROLL,C.horizontal,sizeof C.horizontal);
    raster(v);
    s16 level=16;
#if LINK_HORIZON
    if (t<48) level=div_u(t+32,5);
#else
    if (t<64) level=t>>2;
#endif
    if (t>=748) level=lo(16,762-lo(762,t));
    else if (t>=384 && t<400) level=16+((400-t)>>1);
    else if (t>=576 && hit>=8) level=17;
    const u16 *ink=art_horizon.palette;
    if (pressure) ink=afterglow[(pressure+(playing_bend(pressure)>>1))>>1];
    if (level>16) title_flash(ink,C.palette,level-17);
    else if (level!=16) tint(C.palette,ink,64,level);
    else memcpy(C.palette,ink,128);
    if (t>=384) {
        u16 spark=(t-384)%72;
        if (spark<14) {
            u16 k=49+spark;
            C.palette[k]=wash(C.palette[k],9);
            C.palette[k+1]=wash(C.palette[k+1],5);
        }
    }
    cram(0,C.palette,128);
    glints(t,pan,tune&15);
}
