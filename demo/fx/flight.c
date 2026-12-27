/* A perspective chase with a procedural metal arch in front of two
   moving surfaces. A curved profile is shared by every near gate. */
#include "fx.h"

extern const Plate art_bay,art_gate;
extern const u8 buoys[496*32];
extern const u16 dive_pal[17][64];
extern void arc_lines(void *v,void *h,s32 q,s32 dq,s16 slope,s16 pos);
extern void sea_lines(void *v,void *h,u16 horizon,s16 sky,s32 pos,s32 velocity,
                      s32 curvature,u16 phase,const u16 *depth,s16 end);
extern void fly_reflect(s16 *v,s16 *h,u16 count,s16 dy,s16 dx,const s16 *sine,u16 shift);

typedef struct {
#if LINK_GEOMETRY || LINK_FLIGHT
    /* The final 100 bytes become projection scratch after launch. */
    u8 handler[158];
    u16 shade;
#endif
    s16 line[257][2];
} Channel;
typedef struct {
    Channel scan[2];
    s16 H[224][2];
    u16 depth[160],page;
    Sprite s[80];
    u16 palette[64];
    s16 phase[768];
    s16 steering;
} Harbor;

#if LINK_GEOMETRY || LINK_FLIGHT
#include "geometry/inlet.h"
extern const u8 flight_irq[60];
extern void flight_reset(void);
extern void inlet_arc(void *v,void *h,s32 square,s16 eye,s16 tilt,s16 pos);
#define F (*(Harbor *)(work+HARBOR_BASE))
_Static_assert(HARBOR_BASE+sizeof(Harbor)<=sizeof(work), "harbor exceeds scratch");
#else
#define F (*(Harbor *)work)
#endif
#define BUOY 1014
/* Four samples per scanline, one sample of travel per tick. The small
   crests stay below the line grid's Nyquist limit even during a bank. */
static inline s16 reflection(u16 i)
{
    return wave(i*9)+(wave(i*17)>>1);
}

static inline const s16 *water_at(u16 row,u16 t)
{
    /* Anchor the phase to the screen. A one-line step of the reflected
       horizon must not kick the wave forward or backward four ticks. */
    return F.phase+(u8)(4*(row-100)-t);
}

void flight_init(void)
{
#if LINK_GEOMETRY
    inlet_init();
#endif
#if LINK_GEOMETRY || LINK_FLIGHT
    for (u16 i=0;i<2;i++) memcpy(F.scan[i].handler,flight_irq,sizeof flight_irq);
#endif
    /* Double-height planes. The hole between the two water banks holds
       both the sprite table and the per-line horizontal offsets. */
    reg(16,0x11);
    paint(&art_bay,PLANE_B);
    vram(0xf800,art_bay.tiles+art_bay.bytes,2048);
    paint(&art_gate,PLANE_A);
    cram(0,art_bay.palette,128);
    memcpy(F.palette,art_bay.palette,128);
    vram(BUOY*32,buoys,sizeof buoys);
    lights_load(1510);
    for (u16 i=0;i<768;i++) F.phase[i]=reflection(i);
    for (u16 i=0;i<160;i++) F.depth[i]=div_u(65520,i+1);
    F.page=0;
#if LINK_GEOMETRY || LINK_FLIGHT
    set_hint((void (*)(void))F.scan[0].handler);
    set_scan_start(flight_reset);
    reg(0,0x14);
#else
    stream_lines();
#endif
}

static u16 distant(u16 n,s16 x,s16 y,u16 r)
{
    if (r<=24) {
        u16 big=r>16;
        u16 b=P3|BUOY;
        if (big) b+=24+(r-17)*9;
        else b+=(r-11)*4;
        u16 size=big?SHAPE(3,3):SHAPE(2,2);
        u16 d=big?24:16;
        spr(F.s,n++,x,y,b,size);
        spr(F.s,n++,x-d,y,b|HF,size);
        spr(F.s,n++,x,y-d,b|VF,size);
        spr(F.s,n++,x-d,y-d,b|HF|VF,size);
    } else {
        u16 b=(P3|BUOY)+96+(r-25)*25;
        for (u16 i=0;i<4;i++) {
            u16 side=i&1, up=i&2;
            u16 base=b|(side?HF:0)|(up?VF:0);
            s16 u=x-(side?32:0), v=y-(up?32:0);
            s16 a=x+(side?-40:32), z=y+(up?-40:32);
            spr(F.s,n++,u,v,base,SHAPE(4,4));
            spr(F.s,n++,u,z,base+16,SHAPE(4,1));
            spr(F.s,n++,a,v,base+20,SHAPE(1,4));
            spr(F.s,n++,a,z,base+24,SHAPE(1,1));
        }
    }
    return n;
}

#if LINK_FLIGHT
/* One palette for two skies. Before the wordmark rises, translate each
   sunset tile to its twilight indices in RAM. The temporary patterns
   are in reverse order, so the first highway cells can replace the
   shoreline and the first small rings can replace the lower sky. */
extern const Plate art_horizon;
extern const u8 halo_irq[96];
extern void halo_edges(void *v,void *h,u16 top,u16 bottom,s16 pan,s16 bias,
                       const void *deep,const void *surface);
extern void halo_sea(void *v,void *h,u16 horizon,s16 sky,s32 pos,s32 velocity,
                     s32 curvature,u16 phase,const u16 *depth,s16 end,u16 top);
extern void halo_fold(void *v,void *h,u16 top,u16 bottom);
typedef struct {
    u8 tiles[753][32];
    u16 sky[17][64],tint[17][64];
    u8 pairs[3][256];
    s16 deep[3][512],surface[2][512][2];
    u16 step,loaded;
} Launch;
#define L (*(Launch *)(work+6144))
_Static_assert(6144+sizeof(Launch)<=HARBOR_BASE,"launch and flight overlap");

/* Banks 0,1,2 turn into 0,2,1. The setting sun shares its rose
   highlights with the lights along the edge of the road. */
static const u8 fall[3][16]={
    {0,15,6,3,4,9,1,6,7,5,9,11,6,8,1,10},
    {0,12,15,10,13,3,13,12,5,13,11,12,2,14,11,9},
    {0,1,6,8,9,6,3,4,15,1,6,2,1,14,9,10}
};
static const u16 sunset[16]={
    0,0x200,0x204,0x406,0x42a,0x64e,0x8ce,0xeee,
    0xcee,0xace,0x6ae,0x42c,0x22a,0x26e,0x6ae,0xcee
};
/* The twelve tiles between the SAT and line scroll are enough for
   a diffraction star, its two mirror-image rays and the wake. */
#define FLARE (0xf280/32)
static const u32 spray[12][8]={
    {0x0000000c,0x0000000d,0x0000000d,0x0004000e,0x000040d6,0x00000d67,0x0000de77,0xcdde6777},
    {0x0000d677,0x00000967,0x0000a0d6,0x000a000e,0x0000000d,0x0000000d,0x0000000c,0x00000000},
    {0x00000000,0x00000000,0x00000000,0x000a0000,0xd0900000,0x66000000,0x76ed0000,0x7776eddc},
    {0x776d0000,0x7e000000,0xd0d00000,0x000d0000,0x00000000,0x00000000,0x00000000,0x00000000},
    {0x00000000,0x00000000,0x00000000,0xc0cccd0d,0x00000000,0x00000000,0x00000000,0x00000000},
    {0x00000000,0x00000000,0x00000000,0xdddeeeee,0x00000000,0x40000000,0x00000000,0x00000000},
    {0x00000000,0x00000000,0x0000000a,0xeeefffff,0x0d000dde,0x00000000,0x00000000,0x00000000},
    {0x00000000,0x00000000,0x99a09a00,0xf6777777,0xeeefffff,0x00000000,0x00000000,0x00000000},
    {0x00000000,0x00000000,0x00000a90,0x00d00000,0x000000cd,0x00980000,0x00000000,0x00000000},
    {0x00000000,0x00000000,0x00000000,0x0000ad67,0xe67e0000,0x00000a99,0xc0000000,0x00000000},
    {0x00000000,0x00000000,0x0000ccdd,0x76ed0000,0x000000ef,0x00000000,0x00000000,0x00000000},
    {0x00000000,0xd0000000,0x00000000,0x000cee00,0xf6000000,0x0000e000,0x00000000,0x00000000},
};

static void twilight(u16 half)
{
    u16 step=half>>1;
    u16 start=(half&1)*32;
    for (u16 i=start;i<start+32;i++) {
        u16 j=i>>4;
        u16 to=i<48 ? (j==1?32:j==2?16:0)+fall[j][i&15] : i;
        u16 a=i<48 ? art_horizon.palette[i] : sunset[i-48];
        u16 b=art_bay.palette[to];
        u16 rb=product(a&0xe0e,16-step)+product(b&0xe0e,step)+0x1010;
        u16 g=product(a&0xe0,16-step)+product(b&0xe0,step)+0x100;
        L.tint[step][i]=((rb>>4)&0xe0e)|((g>>4)&0xe0);
    }
}

static void translate(u16 step)
{
    u16 y=step>>3;
    u16 x=(step&7)*6;
    for (u16 i=x;i<x+6;i++) {
        u16 cell=art_horizon.map[y][i];
        u16 bank=(cell>>13)&3;
        u16 t=cell&2047;
        u16 n=753-t;
        const u8 *src=art_horizon.tiles+(t-1)*32;
        const u8 *index=L.pairs[bank];
        u8 *dst=L.tiles[n];
        for (u16 k=0;k<32;k++) *dst++=index[*src++];
        u16 tile=n+(n<116?754:n<626?897:1038);
        L.sky[y][i]=(cell&(HF|VF))|(bank==1?P2:bank==2?P1:0)|tile;
    }
    if (x==42) memset(L.sky[y]+48,0,32);
}

void flight_prepare(u16 t)
{
    if (t==390) {
        L.loaded=L.step=F.page=0;
        for (u16 i=0;i<2;i++) memcpy(F.scan[i].handler,halo_irq,sizeof halo_irq);
    }
    u16 n=L.step++;
    if (n<128) {
        for (u16 i=n*2;i<n*2+2;i++) {
            s16 a=wave(i);
            for (u16 j=i;j<512;j+=256) {
                L.deep[0][j]=a>>7;
                L.deep[1][j]=a>>6;
                L.deep[2][j]=a>>5;
                L.surface[0][j][0]=L.surface[0][j][1]=a>>7;
                L.surface[1][j][0]=a>>7;
                L.surface[1][j][1]=a>>6;
            }
        }
    }
    if (n<96) {
        for (u16 i=n*8;i<n*8+8;i++) F.phase[i]=reflection(i);
        if (n<80) {
            F.depth[n*2]=div_u(65520,n*2+1);
            F.depth[n*2+1]=div_u(65520,n*2+2);
        }
    }
    if (n<24) {
        u16 p=n>>3;
        u16 start=(n&7)*32;
        for (u16 i=start;i<start+32;i++)
            L.pairs[p][i]=fall[p][i>>4]*16+fall[p][i&15];
    } else if (n<160) translate(n-24);
    else if (n<194) twilight(n-160);
    else if (n<209) {
        u16 k=(n-194)*32;
        vram((1048+k)*32,L.tiles[151+k],lo(475-k,32)*32);
    } else if (n<213) {
        u16 k=(n-209)*32;
        vram((1664+k)*32,L.tiles[626+k],lo(127-k,32)*32);
    }
    /* Finish the temporary map only once the chrome has moved offscreen. */
    if (t==648) vram(FLARE*32,spray,sizeof spray);
    if (t==652) vram(754*32,L.tiles,116*32);
    if (t==654) vram(1013*32,L.tiles[116],35*32);
    if (t==655) vram(870*32,art_gate.tiles,3072);
    if (t==656) vram(966*32,art_gate.tiles+3072,art_gate.bytes-3072);
    if (t==657) vram(PLANE_A,art_gate.map,1024);
}

static void launch_banks(u16 t,u16 top,u16 horizon)
{
    const u8 *lower=art_bay.tiles+art_bay.bytes;
    if (t==660) {
        set_scan_start(flight_reset);
        reg(16,0x11);
        vram(PLANE_A+1024,art_gate.map[8],3072);
    }
    if (t==666) vram(PLANE_B+17*128,art_bay.map[17],15*128);
    if (t==672) vram(0xf800,lower,14*128);
    if (t==696) {
        /* Wrap the first two sky rows around the top of plane B.
           The incoming skyline now has eight pixels of clearance. */
        vram(PLANE_B,L.sky[2],15*128);
        vram(0xff00,L.sky[0],2*128);
        vram(PLANE_B+15*128,art_bay.map[15],2*128);
    }
    if (t>696 && L.loaded<753) {
        u16 count=lo(753-L.loaded,64);
        vram((L.loaded+1)*32,art_bay.tiles+L.loaded*32,count*32);
        L.loaded+=count;
    }
    if (t>=714 && t<748) {
        u16 row=(top+128-horizon)>>3;
        vram(PLANE_B+row*128,art_bay.map[row],128);
    }
    if (t==720 || t==721) {
        u16 tile=t==720 ? 754:812;
        vram(tile*32,art_bay.tiles+(tile-1)*32,58*32);
    }
    if (t>=722 && t<=742 && !(t&1)) {
        u16 n=(t-722)*24;
        vram((BUOY+n)*32,buoys+n*32,lo(496-n,48)*32);
        if (t==742) lights_load(1510);
    }
    if (t==748) {
        vram(PLANE_B,art_bay.map,3*128);
        vram(0xff00,lower+14*128,2*128);
    }
}

static u16 beacon(u16 n,s16 x,s16 y,u16 beam)
{
    if (x<=-8 || x>=328) return n;
    spr(F.s,n++,x-7,y-7,HI|P3|FLARE,SHAPE(2,2));
    if (beam) {
        spr(F.s,n++,x-33,y-3,HI|P3|(FLARE+4),SHAPE(4,1));
        spr(F.s,n++,x+1,y-3,HI|P3|HF|(FLARE+4),SHAPE(4,1));
    }
    return n;
}

/* The charges meet at the crown on the snare, race back down and
   split in two where the road breaks through the water. */
static u16 ignition(u16 t,s16 v[][2],s16 eye,s16 r)
{
    u16 n=0;
    s16 phase=t<672 ? 0:t<696 ? div_u((t-672)*64,24):div_u((714-t)*64,18);
    for (u16 i=0;i<5;i++) {
        s16 angle=phase+(t<696?-4:4)*i;
        s16 y=eye-mul8(r,wave(angle));
        if (y>135) y=135;
        if (i && (angle<0 || angle>64)) break;
        s16 w=y+v[y][0];
        if (w<4 && t<672) break;
        s16 x=256+F.H[y][0];
        if (w>=3) w-=3;
        if (!i) {
            u16 shine=t<666 || (t>=671 && t<=675) || (t>=691 && t<=701) || t>=712;
            n=beacon(n,x-w,y,shine);
            if (w>=5) n=beacon(n,x+w,y,shine);
            s16 z=136+div_u((135-y)*2,3);
            spr(F.s,n++,x-w-3,z-3,P3|1528,0);
            spr(F.s,n++,x+w-3,z-3,P3|1528,0);
        } else {
            spr(F.s,n++,x-w-3,y-3,HI|P3|(1529-i),0);
            spr(F.s,n++,x+w-3,y-3,HI|P3|(1529-i),0);
        }
    }
    if (n) {
        s16 w=135+v[135][0];
        s16 x=256+F.H[135][0];
        s16 d=wave(t*8)>>5;
        spr(F.s,n++,x-w-18+d,133,HI|P3|(FLARE+8),SHAPE(4,1));
        spr(F.s,n++,x+w-14-d,133,HI|P3|HF|(FLARE+8),SHAPE(4,1));
    }
    return n;
}

static u16 crest(u16 n,s16 v[][2],u16 y,u16 top,u16 t)
{
    s16 w=y+v[y][0];
    if (w>1) {
        s16 x=256+F.H[y][0];
        u16 shine=top? t<=718 || (t>=730 && t<=733):t>=733;
        n=beacon(n,x-w+3,y,shine);
        if (w>=8) n=beacon(n,x+w-3,y,shine);
    }
    if (t>715) {
        for (u16 i=0;i<4;i++) {
            s16 a=t*7+i*47;
            s16 x=25+i*80+(wave(a)>>3);
            u16 k=HI|P3|(FLARE+8)|(i&1?HF:0)|(top?VF:0);
            spr(F.s,n++,x,y-3+(wave(a*2)>>7),k,SHAPE(4,1));
        }
    }
    return n;
}

void flight_halo(u16 t)
{
    Channel *ch=F.scan+F.page;
    F.page^=1;
    s16 (*v)[2]=ch->line;
    u16 dt=t<714?0:t-713;
    u16 top=136-lo(dt*4,136);
    u16 bottom=lo(136+dt*3,224);
    u16 horizon=136-div_u(dt*29+27,54);
    launch_banks(t,top,horizon);
    if (t<=744) {
        ch->shade=(bottom-1)*4;
        reg(12,0x81);
    }
    if (t>=744 && t<=747) memcpy(ch->handler,flight_irq,sizeof flight_irq);
    s16 pan=wave(t>>1)>>5;
    s16 eye=t<682 ? 125+(((682-t)*(682-t))>>3) : 125-div_u(dt,3);
    s16 r=t<696 ? 46:t<732 ? 46+((t-696)*3>>1):lo(div_u(5500,787-t),255);
    s16 mix=lo(dt,32);
    s16 bend=product(wave(t*2+160)>>3,mix)>>5;
    s16 lane=(product(pan-1,32-mix)+product(wave(t*2)>>4,mix))>>5;
    s16 tilt=mul8(wave(t*2+80),lo(mix,768-t)>>1);
    s16 center=lane+mul8(bend,lo(r,108));
    s16 pos=((center-96)<<7)-product(eye,tilt);
    if (t<676) arc_lines(v,F.H,product(r,r)-product(eye,eye),eye*2-1,tilt,pos);
    else {
        for (s16 i=0;i<5;i++) v[i][0]=-i;
        inlet_arc(v,F.H,product(r,r),eye,tilt,pos);
    }
    if (dt)
        halo_sea(v[top],F.H[top],horizon,mul8(wave(t+7),27)-96,(lane-96)*65536L,
                 ((wave(t*2+160)>>2)-(wave(t*2)>>2))*512L,0,t*32,F.depth,bottom-1,top);
    if (top) halo_edges(v,F.H,top,bottom,pan-32,t<696?0:-16,
                        L.deep[0]+(u8)(t*3),L.surface[0]+(u8)(-t*7));
    if (t>=716 && top) halo_fold(v,F.H,top,bottom);
    u16 n=0;
    if (t<714) n=ignition(t,v,eye,r);
    else {
        if (top) n=crest(n,v,top,1,t);
        if (bottom<224) n=crest(n,v,bottom-1,0,t);
    }
    /* A last sun glint falls to the vanishing point. The first
       moving lights emerge from it on the next three accents. */
    if (t>=708 && t<735) {
        s16 y=t<714 ? 136-2*(714-t):horizon;
        if (t<726) n=beacon(n,160+lane,y,t>=713 && t<=722);
        else spr(F.s,n++,157+lane,y-3,HI|P3|(1528-(t-726)/2),0);
    }
    if (t>=722) {
        for (u16 i=56;i<=200;i+=48) {
            u16 m=div_u(2220,i+2*(768-t));
            if (i==56 && t<726) m=11+t-722;
            if (i==104 && t<726) break;
            if (m<11) break;
            n=distant(n,160+lane+mul8(bend,m),horizon,m);
        }
    }
    sat(F.s,n);
    const u16 *ink=t<696 ? L.tint[lo((t-660)>>1,16)] : art_bay.palette;
    memcpy(F.palette,ink,128);
    u16 p=pulse(t);
    u16 power=hi(p>>4,p&15)>>1;
    F.palette[54]=wash(ink[54],power);
    F.palette[60]=wash(ink[60],power);
    F.palette[61]=wash(ink[61],power);
    F.palette[62]=wash(ink[62],power);
    F.palette[63]=wash(ink[63],power);
    cram(0,F.palette,128);
    vram(HSCROLL,F.H,sizeof F.H);
    raster(v);
}

void flight_join(void)
{
#if LINK_GEOMETRY
    inlet_init();
#endif
    memcpy(F.palette,art_bay.palette,128);
}
#endif

static void gate_light(u16 t,u16 power)
{
    if (t>708) {
        cram(0,dive_pal[lo(div_u(t-708,3),16)],128);
        return;
    }
    static const u16 colors[][4]={
        {0x840,0xc80,0xec2,0xeea}, {0x408,0x82c,0xa6e,0xcce},
        {0x288,0x4ca,0x6ee,0xcee}, {0x822,0xe68,0xeac,0xece}
    };
    u16 *rim=F.palette+48;
    const u16 *led=colors[div_u(t,t<384?96:48)&3];
    rim[7]=FULL;
    rim[6]=power>10 ? 0xeee:0xecc;
    for (u16 i=0;i<4;i++) rim[12+i]=wash(led[i],power>>1);
    rim[9]=power>7 ? 0xaac:0x88e;
    F.palette[45]=power>10 ? 0xcaa:0xa6c;
    F.palette[46]=power>10 ? FULL:0xa8e;
    if (t>=336 && t<=385) {
        /* Palette 2 belongs to the road and the sea around it. Let
           the pink paint sink first, with a blue afterglow on the rails. */
        static const u16 deep[16]={
            0,0x200,0x400,0x620,0x820,0xa40,0xc60,0xc80,
            0xca2,0xec6,0x400,0x620,0x820,0xa40,0xc60,0xc82
        };
        s16 age=t-336;
        for (u16 i=1;i<16;i++) {
            u16 k=t>=384 ? 0:limit((age-(i<10 ? 12:0))>>1,0,16);
            u16 c=i>=13 && i<=14 ? F.palette[i+32]:art_bay.palette[i+32];
            u16 rb=c&0xe0e, g=c&0xe0;
            F.palette[i+32]=(((rb*16+product((deep[i]&0xe0e)-rb,k)+16*257)>>4)&0xe0e)
                          | (((g*16+product((deep[i]&0xe0)-g,k)+256)>>4)&0xe0);
        }
        cram(64,F.palette+32,64);
    } else cram(90,F.palette+45,38);
}

/* Each unit of the second difference is applied d*(d-1)/2 times by
   row d. Keep 16 fractional bits all the way to the scroll table.
   The first turn eases in over one beat after the first three gates. */
static s16 road_curve(u16 t)
{
    if (t<=144 || t>=384) return 0;
    s16 curve=3*wave(t+46);
    if (t>=168) return curve;
    u16 phase=div_u((t-144)*16+1,3);
    return (product(curve,256-cosine(phase))+256)>>9;
}

static inline s16 between(s16 a,s16 b,u16 part)
{
    return a+((product(b-a,part)+128)>>8);
}

void flight_draw(u16 t)
{
    s16 (*v)[2]=F.scan[F.page].line;
    F.page^=1;
    s16 steering=0;
    if (!t) F.steering=0;
    if ((solo_level || F.steering) && t<714) {
        s16 force=lo(solo_level,lo(t,714-t));
        s16 requested=(force>>1)+playing_bend(force);
        /* Bound the camera turn independently of a fast PSG attack.
           Sample halfway along this refresh's change in heading. */
        s16 delta=limit(requested-F.steering,-2,2);
        steering=F.steering+((delta+1)>>1);
        F.steering+=delta;
    }
    u16 bank=t*2+steering;
    s16 sway=wave(t+7-steering);
    s16 swing=wave(bank),target=wave(bank+160);
    s16 curve=road_curve(t);
    /* A PAL refresh spans 6/5 score ticks. The five visible phases in
       each six-tick group fall 0, 1/5, 2/5, 3/5 and 4/5 past the tick. */
    if (is_pal && t<384) {
        u16 part=51*(t%6);
        swing=between(swing,wave(bank+2),part);
        target=between(target,wave(bank+162),part);
        sway=between(sway,wave(t+8-steering),part);
        curve=between(curve,road_curve(t+1),part);
    }
    s16 eye=107+(swing>>5);
    s16 pan=mul8(sway,27);
    u16 speed=t<384 ? t:(t-384)*2;
    u16 age=t>=744 ? lo((t-744)*3,47):speed%48;
    s16 r=div_u(2220,56-age);
    s32 lane8=product(swing,35);
    s16 lane=lane8>>8;
    s16 bend=target>>3;
    s16 tilt=mul8(wave(bank+80),lo((r-35)>>1,27));
    s16 center=lane+mul8(bend,r);
    u16 lights_at=1510;
#if LINK_GEOMETRY
    if (t>=720) lights_at=INLET_LIGHTS;
    if (t>760) inlet_leave(t);
    else {
        if (t>=390 && t<=744) inlet_build(t);
        if (t>=741) {
            inlet_arc(v,F.H,product(r,r),eye,tilt,((center-96)<<7)-product(eye,tilt));
            inlet_open(t,v,F.H,pan,water_at(100,t),r);
        } else
#endif
        {
            arc_lines(v,F.H,product(r,r)-product(eye,eye),eye*2-1,tilt,
                      ((center-96)<<7)-product(eye,tilt));
            /* A two-beat swell. Each line crosses the surface once.
               Stagger neighbouring lines to feather the crest without
               flashing alternate fields or storing transition graphics. */
            s16 front=240;
            if (t>=384) front=eye-16;
            else if (t>336) {
                u16 k=div_u((t-336)*128,48);
                u16 progress=(k*12+256-cosine(k)+2)>>2;
                front=240-((product(256-eye,progress)+256)>>9);
            }
            /* Sample at the fractional horizon. As the first visible
               row changes, the rest of the highway stays on its path. */
            s16 fraction=swing&31, rise=target-swing;
            s32 origin=(lane8-96*256)*256-product(rise,4*fraction);
            s32 slope=rise*128L;
            if (curve) {
                origin+=(product(curve,fraction*(fraction+32))+1024)>>11;
                slope-=(product(curve,fraction)+16)>>5;
            }
            u16 end=limit(front+16,eye,224);
            sea_lines(v,F.H,eye,pan-96,origin,slope,curve,t*32,F.depth,end-1);
            if (t>336 && t<384) {
                static const u8 offset[16]={0,10,5,14,2,7,12,4,9,1,15,6,11,3,8,13};
                u16 first=hi(eye,front-24);
                for (u16 y=first;y<end;y++) {
                    if (y+2*offset[y&15]>=front+15) {
                        v[y][1]=127+eye-2*y;
                        F.H[y][1]=pan-96+(*water_at(y,t)>>6);
                    } else {
                        s16 force=limit((s16)y-front+24,0,36);
                        F.H[y][1]+=product(wave(y*11+t*4),force)>>10;
                    }
                }
            }
            if (end<224) {
                u16 range=224-end;
                s16 dx=pan-96;
                fly_reflect(v[end]+1,F.H[end]+1,range,127+eye-2*end,
                            dx,water_at(end,t),t<690?6:5);
            }
        }
#if LINK_GEOMETRY
    }
#endif
    u16 n=0;
    for (u16 i=104;i<=200;i+=48) {
        if (t>=744 || (t>720 && i>=152)) break;
        s16 m=div_u(2220,i-age);
        n=distant(n,160+lane+mul8(bend,m),eye,m);
    }
    if (t>=192) {
        u16 count=t<384 ? 2:4;
        u16 a=t+(t>=384? speed:0);
        for (u16 i=0;i<count;i++) {
            u16 w=(u8)(speed*5+i*64);
            s16 d=22+((w*w)>>9);
            s16 u=mul8(cosine(a),d), z=mul8(wave(a),d);
            s16 x=157+(lane>>1),y=eye-3;
            u16 k=(HI|P3|lights_at)+(w>184 ? 5:w>135 ? 4:w>62 ? 3:2);
            spr(F.s,n++,x+u,y+z,k,0);
            spr(F.s,n++,x-z,y+u,k,0);
            spr(F.s,n++,x-u,y-z,k,0);
            spr(F.s,n++,x+z,y-u,k,0);
            a+=22;
        }
    }
    sat(F.s,n);
#if LINK_GEOMETRY
    if (t>760) return;
    if (t<744)
#endif
        gate_light(t,pulse(t)>>4);
    vram(HSCROLL,F.H,sizeof F.H);
    raster(v);
}
