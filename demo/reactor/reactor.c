/* UNDERTOW, induction chamber. */
#include "md.h"
#include "reactor.h"

typedef struct { u16 y,link,tile,x; } Lamp;
typedef struct { u16 tick,lane; u8 pitch,length; } Hit;
typedef struct { u16 strike,age,pitch,length,flight; } Note;
typedef struct {
    u16 pad0[8][64];
    u16 map[28][64];
    u16 pad1[8][64];
    u16 coords[3][RX_COUNT+4];
    s16 rows[15];
    const Hit *next;
    Note channel[5];
    u16 tick,gate,sub;
    Lamp sat[29];
    u16 age,star;
    /* Distance from the winning sample for every cell of the map. */
    u16 pad2[8][64];
    u16 near[28][64];
    u16 pad3[8][64];
} Machine;

#define machine (*(Machine *)work)
#define STAR_TILT 7
_Static_assert(sizeof(Machine)<=sizeof(work),"reactor work area");
_Static_assert(__builtin_offsetof(Machine,near)-__builtin_offsetof(Machine,map)==RX_NEAR,
               "reactor distance table");

extern const u8 rx_tiles[];
extern const u8 rx_glints[];
extern const u16 rx_body[32][48];
extern const u16 rx_solo[9][4][48];
extern const u16 rx_halo[256][16];
extern const u16 rx_release[16][64];
extern const s16 rx_ripple[4][44][2];
extern const s16 rx_turn[1024];
extern const u16 rx_paths[];
extern const u16 rx_meters[8][7];
extern const Hit rx_notes[];
extern void rx_project(const void *axes,void *points,u16 form);
extern void rx_clear(void *map);
extern void rx_arc(void *to,u16 variation);
extern void rx_open(void *to,u16 aperture);
extern void rx_paint(const void *points,void *map,u16 form);
extern void rx_sweep(void *map);
extern void rx_weave(const void *points,void *map,u16 age);

#if LINK_ASCENT
extern void ascent_prime(u16 step);
extern void ascent_open(u16 step,u16 t,const u16 *panel);
static u16 departure;
#endif

#ifdef RX_STATS
volatile u16 rx_t,rx_start,rx_pose,rx_clear_time,rx_points,rx_stamps,rx_finish;
#define CLOCK ((u16)(vtimer<<8)|VLINE)
#define TRACE(name,value) (name=(value))
#else
#define TRACE(name,value)
#endif

static inline s32 product(s16 a, s16 b)
{
    s32 p;
    __asm__("muls.w %1,%0" : "=d"(p) : "dm"(b), "0"(a));
    return p;
}
static inline s16 q(s16 a,s16 b) { return (product(a,b)+128)>>8; }

static inline s16 sine(s16 a) { return rx_turn[a&1023]; }
static inline s16 cosn(s16 a) { return rx_turn[(a+256)&1023]; }
static inline u16 third(u16 x)
{
    u32 product;
    __asm__("mulu.w #21846,%0" : "=d"(product) : "0"(x));
    return product>>16;
}

static void listen(u16 t)
{
    const Hit *p=machine.next;
    while(p->tick<=t) {
        Note *note=&machine.channel[p->lane];
        /* On a two-tick PAL step, only the last tick of a note that
           starts now has the new pitch. Preserve the earlier velocity. */
        if(p->tick>machine.tick+1) note->flight+=note->pitch-p->pitch;
        note->strike=p->tick;
        note->pitch=p->pitch;
        note->length=p->length;
        p++;
    }
    machine.next=p;
    for(u16 i=0;i<5;i++) {
        Note *note=machine.channel+i;
        note->age=t-note->strike;
        note->flight+=(t-machine.tick)*(note->pitch+12);
    }
    machine.tick=t;
    u16 a=machine.channel[2].age;
    machine.gate=a<9?9-a:0;
    machine.sub=a<5?a*2:a<23?10-((a-5)>>1):0;
}

static inline s16 enter(s16 progress)
{
    if(progress<=0) return 0;
    if(progress>=24) return 256;
    return 128+(sine((progress-12)*21)>>1);
}

static void pose(u16 t,u16 form,s16 bend)
{
    s16 *r=machine.rows;
    s16 kick=machine.gate, sub=machine.sub;
    s16 bright=machine.channel[4].pitch-60;
    s16 bass=machine.channel[0].pitch-34;
    if(form==3) {
        /* Unwind the circular path into two helical conductor rails. */
        s16 u=t-576;
        s16 mix=enter(u);
        s16 width=q(71+(sub>>1),256-mix)+q(62+sub+(bass>>1),mix);
        s16 amp=q(width,enter(761-t));
        s16 phase=u*11+q(42,sine(u*9))+q(bend*6,mix);
        if(u>144) {
            s16 v=u-144;
            phase+=(v*v)>>1;
        }
        s16 a=q(amp,256-mix),b=q(amp,mix);
        s16 c=cosn(phase),s=sine(phase);
        r[0]= q(a,c)*2; r[1]= q(a,s)*2;
        r[2]= q(b,c)*2; r[3]= q(b,s)*2; r[4]=0;
        /* Blend the iris's Y cosine into equal spacing on the rail. */
        r[5]=-q(105,256-mix)*2;
        r[6]=0x8080-(product(243,mix)>>1);
        r[7]=9*mix;
        r[8]=r[9]=0;
        r[10]=-r[1]; r[11]=r[0];
        r[12]=-r[3]; r[13]=r[2]; r[14]=0;
        return;
    }
    s16 yaw,pitch,roll;
    if(form==0) {
        s16 sweep=third(t*16);
        yaw=sweep+q(36,sine(2*sweep));
        pitch=q(128,sine(4*t));
        roll=2*t-q(44,sine(6*t));
    } else if(form==1) {
        s16 u=t-192;
        s16 sweep=third(u*16);
        yaw=q(132,sine(sweep));
        pitch=q(48,sine(2*sweep))-q(128,256-enter(u));
        roll=352+u*5+q(24,sine(sweep));
    } else {
        s16 u=t-384;
        s16 sweep=third(u*16);
        yaw=q(88,sine(sweep));
        pitch=q(70,sine(2*sweep));
        roll=768+third(u*20);
        /* Lose the extra tilt as the iris takes the shape of the rails. */
        bend=q(bend,enter(576-t));
    }
    yaw+=5*bend;
    pitch+=3*bend;
    roll+=bend;
    s16 cy=cosn(yaw), sy=sine(yaw);
    s16 cp=cosn(pitch), sp=sine(pitch);
    s16 cr=cosn(roll), sr=sine(roll);
    s16 a=q(sy,sp),b=q(cy,sp);
    s16 m[3][3]={
        {q(cy,cr)-q(a,sr),-q(cp,sr),q(sy,cr)+q(b,sr)},
        {q(cy,sr)+q(a,cr), q(cp,cr),q(sy,sr)-q(b,cr)},
        {-q(sy,cp),sp,q(cy,cp)}
    };
    if(!form) {
        s16 mix=enter(192-t);
        s16 ring=60+(sub>>1);
        s16 lobe=q(29+(kick>>1),mix);
        s16 depth=q(44+bright,mix);
        for(u16 i=0;i<3;i++,r+=5) {
            r[0]=q(lobe,m[i][0])*2;
            r[1]=q(lobe,m[i][1])*2;
            r[2]=q(ring,m[i][0])*2;
            r[3]=-q(ring,m[i][1])*2;
            r[4]=q(depth,m[i][2])*2;
        }
    } else if(form==1) {
        /* Split the double circle, tilt its halves in opposite directions
           and then bring them together on the next change of instrument. */
        s16 mix=enter(t<288?t-192:384-t);
        s16 tilt=q(111+q(19,sine(t*9))+bright,mix);
        s16 offset=q(37+(kick>>1)-((bend<0?-bend:bend)>>1),mix);
        s16 radius=60+(sub>>1)-q(4,mix);
        s16 height=q(radius,cosn(tilt)), depth=q(radius,sine(tilt));
        s16 braid=q(kick>>1,mix);
        for(u16 i=0;i<3;i++,r+=5) {
            r[0]=q(offset,m[i][0])*2;
            r[1]=q(radius,m[i][0])*2;
            r[2]=-q(height,m[i][1])*2;
            r[3]=q(depth,m[i][2])*2;
            r[4]=q(braid,m[i][2])*2;
        }
    } else {
        s16 rise=enter(t-384);
        s16 mix=enter(576-t);
        s16 w=60+(sub>>1)+q(11,rise);
        s16 h=q(w,mix)+q(105,256-mix);
        s16 petals=q(q(10+(kick>>1),rise),mix);
        s16 depth=q(q(20+bright,rise),mix);
        for(u16 i=0;i<3;i++,r+=5) {
            r[0]=q(w,m[i][0])*2;
            r[1]=-q(h,m[i][1])*2;
            r[2]=q(petals,m[i][0])*2;
            r[3]=q(petals,m[i][1])*2;
            r[4]=q(depth,m[i][2])*2;
        }
    }
}

static inline const u16 *meter(const Note *n,s16 floor)
{
    s16 s=2+((s16)n->pitch-floor)/2;
    if(n->age>=n->length) s-=(n->age-n->length);
    if(!n->length || s<0) s=0;
    return rx_meters[s>7?7:s];
}

static inline void spark_gap(const Note *n,u16 right)
{
    if(n->length && n->age<6) {
        u16 frame=n->age<4?n->age&1:2;
        rx_arc(&machine.map[13][32+right*18],frame*2+right);
    }
}

static inline void pressure(const Note *n)
{
    if(n->age<2) return;
    s16 top=82-7*(n->age-2);
    if(top<=-44) return;
    u16 pair=(n->pitch>=35 && n->age<11)?2:0;
    u16 skip=0;
    if(top<0) { skip=-top; top=0; }
    /* Stop at the centre so the quiet tail of one wave cannot erase
       the other one on the first two ticks. */
    u16 trim=top>68?top-68:0;
    u16 bytes=(44-skip-trim)*4;
    vram(HSCROLL+4*top,rx_ripple[pair]+skip,bytes);
    vram(HSCROLL+896-4*top-bytes,rx_ripple[pair+1]+trim,bytes);
}

static inline void flare(Lamp *s,u16 x,u16 y,u16 code,u16 strength)
{
    s[0].x=x+112;
    s[0].y=y+112;
    s[0].tile=code+strength*16;
    s[1].x=x+96;
    s[2].x=x+144;
    s[1].y=s[2].y=y+124;
    u16 ray=code+64+strength*2;
    s[1].tile=ray|0x800;
    s[2].tile=ray;
}

static void charge(Lamp *s,const Note *n,u16 right,u16 form)
{
    u16 k=right?4096-n->flight:n->flight;
    u16 link=(form&1);
    if(form==3) {
        k=(right?RX_HIGH_RAIL:RX_LOW_RAIL)-n->flight;
    } else if(form) {
        k+=(right?RX_HIGH_OFFSET:RX_LOW_OFFSET)
           +product(machine.tick-192,right?RX_HIGH_STEP:RX_LOW_STEP);
        if(form==2) k-=3840;
    }
    u16 phase=((k&8191)*7)>>link;
    s16 frac=phase&1023;
    const u16 *route=rx_paths+3+(phase>>10);
    if(link) route+=RX_COUNT+6+((right^(form==3))?RX_COUNT/2+6:0);
    s16 trail=!right&&form!=3?-1:1;
    u16 id=*route;
    u16 *px=machine.coords[0]+id;
    u16 *py=machine.coords[1]+id;
    s16 x=(px[0]+(product(px[1]-px[0],frac)>>10))>>2;
    s16 y=(py[0]+(product(py[1]-py[0],frac)>>10))>>2;
    s16 z=(s8)(machine.coords[2][id]>>2);
    u16 brightness=n->age<2?3:n->age<6?2:n->age<n->length?1:0;
    if(z<0 && brightness) brightness--;
    flare(s,32+x,y-16,0xe000|1664,brightness);
    for(u16 i=0;i<3;i++) {
        route+=trail;
        u16 j=*route;
        s[3+i].x=156+(machine.coords[0][j]>>2);
        s[3+i].y=108+(machine.coords[1][j]>>2);
        s[3+i].tile=0xe000|(1664+144+(brightness>i?brightness-i:0));
    }
}

static void lamps(u16 t,u16 form,u16 pressure,s16 pitch)
{
    u16 strike=pulse(t);
    u16 power=(machine.gate>>1)+((strike&15)>>2);
    u16 phase=(t>>1)&15;
    if(power>7) power=7;
    if(t>=730) {
        u16 glow=(t-730)>>1;
        cram(0,rx_release[glow>15?15:glow],128);
    } else if(pressure) {
        u16 sweep=(phase+(pressure>>2)+(pitch>>2))&15;
        cram(0,rx_halo[form*64+sweep*4+(power>>1)],32);
        cram(32,rx_solo[4+(pitch>>3)][(pressure-1)>>3],96);
    } else {
        cram(0,rx_halo[form*64+phase*4+(power>>1)],32);
        cram(32,rx_body[form*8+power],96);
    }

    const u16 *left=meter(machine.channel+1,52);
    const u16 *right=meter(machine.channel+3,61);
    Lamp *s=machine.sat;
    for(s16 i=0;i<7;i++) {
        s[2*i].tile=0xc000|left[i];
        s[2*i+1].tile=0xe800|right[i];
    }
    charge(s+14,machine.channel+1,0,form);
    charge(s+20,machine.channel+3,1,form);
    flare(s+26,160,112,0x2000|(1664+72),(machine.gate>>2)+(machine.channel[4].age<5));
}

static void chamber_scroll(void)
{
    /* A and B share one 64-cell-wide map. The two 256-pixel-wide
       surfaces meet behind the walls of the pressure vessel. */
    u32 *scroll=(u32 *)machine.map;
    for(u16 i=0;i<224;i++) scroll[i]=0x0020ff20;
    vram(HSCROLL,scroll,896);
}

static void start(void)
{
#if LINK_ASCENT
    departure=0;
#endif
    reg(4,6);
    reg(11,3);
    reg(12,0x89);
    machine.next=rx_notes;
    machine.tick=0;
    machine.age=machine.star=0;
    memset(machine.channel,0,sizeof(machine.channel));
    for(u16 i=0;i<14;i++) {
        Lamp *s=machine.sat+i;
        s->y=128+32*(i>>1);
        s->x=(i&1)?416:128;
        s->link=0xf00|(i+1);
    }
    for(u16 i=14;i<29;i++) {
        u16 k=(i-14)%6;
        machine.sat[i].link=(i==28?0:i+1)|(k==0?0xf00:k<=2?0x400:0);
    }
}

void reactor_init(void)
{
    chamber_scroll();
    vram(32,rx_tiles,RX_TILES*32);
    vram(0xd000,rx_glints,148*32);
    start();
}

#if LINK_REACTOR
/* The glass filament becomes the trefoil. Ask the same camera and FM
   event reader for its initial vertices while the chamber loads. */
void reactor_trace(s16 (*p)[3])
{
    _Static_assert(RX_COUNT==56 && sizeof(Machine)<=16384,"filament storage");
    machine.next=rx_notes;
    machine.tick=0;
    memset(machine.channel,0,sizeof(machine.channel));
    listen(0);
    pose(0,0,0);
    rx_project(machine.rows,machine.coords,0);
    for(u16 i=0;i<RX_COUNT;i++) {
        u16 j=rx_paths[3+i];
        p[i][0]=(machine.coords[0][j]>>2)-128;
        p[i][1]=(machine.coords[1][j]>>2)-128;
        p[i][2]=(s8)(machine.coords[2][j]>>2);
    }
}

/* The isolated chime uses only C000, F000 and F800. The two
   scroll words per line can occupy their final addresses immediately. */
void reactor_prime(u16 stage)
{
    enum { LAST = (RX_TILES+127)/128 };
    if (stage<LAST) {
        u16 offset=stage<<12;
        u16 len=(stage==LAST-1)?RX_TILES*32-offset:4096;
        vram(32+offset,rx_tiles+offset,len);
    } else if (stage==LAST) vram(0xd000,rx_glints,148*32);
    else if (stage==LAST+1) chamber_scroll();
}

void reactor_join(void)
{
    reg(16,1);
    start();
}
#endif

void reactor_draw(u16 t)
{
    TRACE(rx_t,t);
    TRACE(rx_start,CLOCK);
#if LINK_ASCENT
    /* Once the rails are straight the shaft takes over, including work[].
       Count presentations here so a PAL tick skip never skips a transfer. */
    if(t>=762) {
        ascent_open(departure++-11,t,rx_meters[0]);
        TRACE(rx_finish,CLOCK);
        return;
    }
#endif
    u16 form=t<192?0:t<384?1:t<576?2:3;
    listen(t);
    /* Bend the full 3D basis and the linked rings' separation. The
       moving lights follow the very same samples as the metal. */
    s16 level=solo_level;
    s16 pitch=0,bend=0;
    if(level && t>8 && t<728) {
        if(level>t-8) level=t-8;
        if(level>728-t) level=728-t;
        pitch=solo_bend;
        if(pitch>level) pitch=level;
        if(pitch< -level) pitch=-level;
        bend=(level>>3)+(pitch>>1);
        if(bend< -12) bend=-12;
    } else level=0;
    pose(t,form,bend);
    TRACE(rx_pose,CLOCK);
    /* Age one row of the distance table per picture. All of it stays
       within the range that a signed difference of ages can order. */
    u16 age=--machine.age&255;
    u32 far=(u16)((age+1)<<8);
    far|=far<<16;
    u32 *row=(u32 *)machine.near[-age&31];
    for(u16 i=0;i<8;i++) { *row++=far; *row++=far; }
    /* The star has the front surface to itself, unless the controller
       tilts it so far that it can cross itself. Its first picture still
       sorts by name word and leaves a clean back wall for the next. */
    u16 star=0;
    if(form==2 && bend>-STAR_TILT && bend<STAR_TILT) star=machine.star?2:1;
    if(star==2) rx_sweep(machine.map);
    else rx_clear(machine.map);
    machine.star=star;
    TRACE(rx_clear_time,CLOCK);
    rx_project(machine.rows,machine.coords,form);
    TRACE(rx_points,CLOCK);
    if(star==2) rx_weave(machine.coords,machine.map,age);
    else rx_paint(machine.coords,machine.map,t>=744||star?4:t>=600?5:form);
    TRACE(rx_stamps,CLOCK);
    spark_gap(machine.channel+1,0);
    spark_gap(machine.channel+3,1);
    if(t>=744) rx_open(&machine.map[0][40],t>=756?3:(t-744)>>2);
    pressure(machine.channel+2);
    lamps(t,form,level,pitch);
    vram(PLANE_A,machine.map,sizeof(machine.map));
    vram(SAT,machine.sat,sizeof(machine.sat));
#if LINK_ASCENT
    if(t>=736 && departure<11) ascent_prime(departure++);
#endif
    TRACE(rx_finish,CLOCK);
}
