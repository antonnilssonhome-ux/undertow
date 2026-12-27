/* UNDERTOW, bars 112 through 119. */
#include "md.h"
#include "daybreak_table.h"
#include "geometry/surface.h"

typedef struct {
    u16 *even, *odd;
    const s16 *focus;
    s16 u,v, cosine, sine;
    u16 last;
} Camera;
typedef struct {
    u16 y, shape, pattern, x;
} Sprite;
typedef struct {
    u16 map[2][14*64];
    s16 offset[2], pan[56], sky[56];
    Sprite sat[62];
} Picture;
_Static_assert(sizeof(Camera)==22, "camera layout disagrees with floor.s");
_Static_assert(2*sizeof(Picture)<=10240, "oversize daybreak buffers");
_Static_assert(sizeof day_sprites==253*32, "regenerate Daybreak wing and wake patterns");
extern void day_project(const Camera *v);
extern void day_shimmer(Sprite *sat, s16 y, s16 x, u16 t, u16 phase);

typedef struct {
    s16 radius, side, height, pitch, sun, x, y, bank;
} Flight;

typedef struct {
    u16 t;
    Flight view;
} Key;

#if LINK_CODA
extern void orbit_climb(u16 step,u16 t,u16 top);
static u16 outbound;
#endif

#ifdef DAYBREAK_CHECK
/* Keep the last presented picture and its controls intact while the
   next transform runs. The production build uses one map pair. */
typedef struct {
    Picture picture;
    volatile Flight pose;
    volatile u16 time,level;
} Probe;
_Static_assert(2*sizeof(Probe)<=10240, "oversize diagnostic buffers");
static Probe *buffer;
#define SUN (buffer->picture)
#else
#define SUN (*(Picture *)work)
#endif

static inline s16 mix(s16 a,s16 b,s16 phase)
{
    s32 delta=b-a;
    __asm__ ("muls.w %1,%0" : "+d"(delta) : "d"(phase) : "cc");
    return a+(delta>>8);
}

static u16 flight(Flight *v,u16 t)
{
    /* A high sustained note on the exit from the water, two glides,
       a passage through shadow, and an ascent above the solar clock. */
    static const Key key[]={
        {  0, {149,  14,  60, 16,133,160, 95, 0}},
        { 48, {124,  -4,  72, 17,140,126, 78,-2}},
        { 96, {104,  28,  83, 12,159,102, 55,-1}},
        {162, { 88,  38,  95, 12,175,169, 57, 2}},
        {192, { 86,   9,  85, 13,172,211, 78, 3}},
        {252, { 93, -23,  67, 21,138,238, 92, 0}},
        {288, {109, -43,  72, 23,116,221, 78,-2}},
        {360, {120,   8,  95, 16,102,157, 59,-1}},
        {384, {113,  17, 100, 13,101,132, 71,-2}},
        {456, { 91, -12,  89, 15,118, 72, 88, 0}},
        {480, { 80, -45,  74, 15,132, 83, 72, 2}},
        {534, { 92, -27,  80, 14,157,153, 50, 2}},
        {576, {110,   2,  96, 12,166,177, 69, 0}},
        {642, {106,  -5,  92, 16,153,153, 85,-1}},
        {672, {100,  -8,  91, 20,151,145, 78, 0}},
#if LINK_CODA
        {720, { 83,   8,  86,132,148,185, 47, 2}},
        {762, { 83,   8,  86,268,147,192, 84, 0}}
#else
        {720, { 83,   8,  86,132,148,185, 35, 2}},
        {762, { 83,   8,  86,268,144,191,-63, 0}}
#endif
    };
    if(t>762)t=762;
    _Static_assert(sizeof(key)/sizeof(*key)==17,"flight intervals");
    const Key *k=key;
    if(t>k[8].t) k+=8;
    if(t>k[4].t) k+=4;
    if(t>k[2].t) k+=2;
    if(t>k[1].t) k++;
    u16 elapsed=(t-k->t)<<7;
    u16 duration=k[1].t-k->t;
    u16 j=elapsed/duration;
    s16 w=128-(cosine(j)>>1);
    #define MIX(a) v->a=mix(k[0].view.a,k[1].view.a,w)
    MIX(radius);
    MIX(side);
    MIX(height);
    MIX(pitch);
    MIX(sun);
    MIX(x);
    MIX(y);
    MIX(bank);
    #undef MIX
    /* As the solo rises the ray banks across the dial and climbs.
       Move the camera across the same arc. The sun, its occluder and
       the glints consequently slide together behind the ray. */
    s16 power=solo_level;
    if(power && t>32 && t<672) {
        if(power>t-32) power=t-32;
        if(power>672-t) power=672-t;
        s16 bend=solo_bend;
        if(bend>power) bend=power;
        if(bend< -power) bend=-power;
        v->radius-=power>>1;
        v->side+=bend;
        v->height+=bend>>1;
        v->x+=(power>>2)+bend;
        v->y-=(power>>2)+(bend>>1);
        v->bank+=bend>>3;
        v->sun-=(power>>2)+(bend>>1);
        return 1;
    }
    return 0;
}

static u16 grade(u16 t)
{
    if(t<96) return 0;
    if(t<160) return (t-96)>>3;
    if(t<336) return 8;
    if(t<384) return 8+(u16)(t-336)/6;
    if(t<480) return 16;
    if(t<576) return 16+(u16)(t-480)/12;
    if(t<672) return 24;
    return t<752 ? 24+(u16)(t-672)/10 : 32;
}

static inline void emit(Sprite *s,s16 x,s16 y,u16 pattern)
{
    s->x=x+128;
    s->y=y+128;
    s->pattern=pattern;
}

/* During the playable phrase six drifting stars detach from the sky.
   Record the actual tip positions on successive refreshes so a quick
   change in direction leaves two separate arcs in the wake. */
typedef struct { s16 x,left,right; } Trace;
#define TRACK ((Trace *)(work+10240))
static u16 trail;

/* Flare pattern 250 spans four tiles. It has a longer ray extending
   towards the wing so the two outside edges still fit in 320 pixels. */
static void gleam(Sprite *s,s16 x,s16 y,s16 left,s16 right)
{
    u16 j=trail++;
    Trace *p=TRACK+(j&7);
    p->x=x;
    p->left=y-11+2*left;
    p->right=y-11+2*right;
    s[0].shape=0x500+35;
    s[1].shape=0x500+36;
    emit(s,p->x-42,p->left-4,0x80fa);
    emit(s+1,p->x+26,p->right-4,0x88fa);
    s+=2;
    for(u16 k=1;k<3 && j>=3*k;k++,s+=2) {
        p=TRACK+((j-3*k)&7);
        emit(s,p->x-41,p->left+8*k,0x80fa-k);
        emit(s+1,p->x+34,p->right+8*k,0x80fa-k);
    }
}

static void manta(Sprite *s,const Flight *p,u16 t,u16 playing)
{
    s16 beat=cosine(3*t)>>6;
    s16 left=4+beat-p->bank;
    s16 right=4+beat+p->bank;
    if(left<0)left=0;
    if(left>8)left=8;
    if(right<0)right=0;
    if(right>8)right=8;
    s16 centre=p->y+(wave(t*2)>>6);
    if(playing) gleam(s+34,p->x,centre,left,right);
    else trail=0;
    for (u16 echo=0;echo<2;echo++,s+=5) {
        s16 flip=echo?-1:1;
        s16 x=p->x+(echo?wave(3*t)>>6:0);
        s16 y=centre;
        if(echo) {
            y=224+2*p->pitch-y;
            if(y>248)y=272;
        }
        u16 wing=echo?0xf000+174:0x8000+1;
        u16 base=echo?0xf000+234:0x8000+109;
        if(echo) {
            left=(left+1)>>1;
            right=(right+1)>>1;
        }
        emit(s,x-8,y-16,base);
        emit(s+1,x-38,y-12,wing+0x800+12*left);
        emit(s+2,x+6,y-12,wing+12*right);
        s16 twist=wave(4*t)>>7;
        emit(s+3,x-4,y+flip*16-4,base+10+twist);
        emit(s+4,x-4+twist,y+flip*24-4,base+10+(wave(4*t-24)>>7));
    }
}

static void eclipse(Sprite *s,const Flight *p,u16 t)
{
    s16 x=p->sun;
    s16 y=72+p->pitch;
    s16 j=(pulse(t)&15)>>3;
    emit(s,x-64-j,y-64-j,0xe000+1408);
    emit(s+1,x-32,y-64-j,0xe000+1424);
    emit(s+2,x,y-64-j,0xe800+1424);
    emit(s+3,x+32+j,y-64-j,0xe800+1408);
    emit(s+4,x-64-j,y-32,0xe000+1440);
    emit(s+5,x+32+j,y-32,0xe800+1440);
    emit(s+6,x-64-j,y,0xf000+1440);
    emit(s+7,x+32+j,y,0xf800+1440);
    s+=8;
    if(t<318 || t>515) y=-172;
    else if(t<384) x+=t-384;
    else if(t>450) x+=t-450;
    emit(s,x-32,y-32,1456);
    emit(s+1,x,y-32,1456+0x800);
    emit(s+2,x-32,y,1456+0x1000);
    emit(s+3,x,y,1456+0x1800);
}

static u16 shadow,incoming;

/* Change the water's reflection as the moon crosses the disc. Each
   transfer reaches one four-pixel word of all 48 reflected tiles. */
static void darken(u16 t)
{
    static const u8 order[16]={0,9,4,13,2,11,6,15,8,1,12,5,10,3,14,7};
    u16 level=t<352 || t>=482 ? 0 : t<384 ? (t-352)>>1 :
              t<450 ? 16 : (482-t)>>1;
    if(level==shadow)return;
    u16 j=level>shadow ? order[shadow++] : order[--shadow]+16;
    vram_step(122*32+2*(j&15),day_ripples+48*j,96,32);
}

/* The back half is always zero. Choose the DMA source to put the
   scroll split immediately above the first projected strip. */
static void pan_rows(u16 address,s16 *line,s16 shift,u16 horizon)
{
    u16 rows=horizon>>3;
    if(rows>28)rows=28;
    u32 pair=((u32)(u16)shift<<16)|(u16)shift;
    s16 *dst=line;
    __asm__ volatile(".rept 14\n move.l %1,(%0)+\n .endr"
                     : "+a"(dst) : "d"(pair) : "memory","cc");
    vram_step(address,line+28-rows,56,32);
}

static void configure(void)
{
    shadow=0;
    incoming=1;
#if LINK_CODA
    outbound=0;
#endif
#ifdef DAYBREAK_CHECK
    buffer=(Probe *)work;
#endif
    /* The projector and sprite routines write all visible words. The
       second half of each pan table holds the stationary water rows. */
    memset(SUN.pan+28,0,56);
    memset(SUN.sky+28,0,56);
    for (u16 i=0;i<10;i++) {
        u16 j=i%5;
        u16 shape=j==0?0x700:j<=2?0xe00:0;
        SUN.sat[i].shape=shape+i+1;
    }
    for (u16 i=50;i<62;i++) SUN.sat[i].shape=0xf00+(i<61?i+1:0);
#ifdef DAYBREAK_CHECK
    memcpy(buffer+1,buffer,sizeof(Probe));
#endif
}

#if LINK_DAYBREAK
/* Only reached on the uninterrupted path from Ascent. Its final hull
   and lamps have left the screen before these writes take effect. */
void daybreak_join(void)
{
    configure();
    reg(16,0x11);
    reg(2,0x30);
    reg(7,0);
    reg(11,2);
    reg(12,0x89);
    vram_clear_step(0xbc00,56,32);
    vram(0xd000,day_stars+2048,2048);
    vram_clear(0xdc80,384);
    vram(0xef80,day_sky+1984,128);
}
#endif

/* Finish the unseen sky while the new sea is in motion. Transfers
   advance per refresh, so skipped PAL song ticks cannot lose a page. */
static void upper_sky(void)
{
    u16 i=incoming-1;
    incoming++;
    if (i<8) {
        u16 off=(7-i)<<9;
        vram(PLANE_A+off,day_stars+(off>>1),512);
    } else if (i<22) {
        u16 off=680*32+((i-8)<<9);
        vram(512*32+off,day_cloud+off,i==21?256:512);
    } else if (i<30) {
        u16 off=(i-22)<<9;
        vram(PLANE_B+off,day_sky+(off>>1),512);
    } else {
        vram(1456*32,day_eclipse,sizeof day_eclipse);
        incoming=0;
    }
}

/* Plane B picks up the outgoing ripples at the identical vertical
   offset. A leads B into perspective. Its interleaved sampling mask
   lets both seas meet in the four rows between the two fronts. */
static void open_sea(u16 t)
{
    if(!t) {
        vram(0xf800,day_lap,1536);
        return;
    }
    u16 front=(t+1)>>1;
    u16 live=front>4 ? front-4 : 0;
    /* The B strips begin four lines into a scroll cell. Include the
       trailing half-cell and keep the last four sky lines stationary. */
    for(u16 i=0;i<12;i++)
        SUN.pan[28+i]=i<=live?0:(day_roll[t*9+i*17]-day_roll[i*17])>>1;
    if(front>12) front=12;
    vram(0xd800,SUN.map[0],front*128);
    if(live) vram(0xf800,SUN.map[1],live*128);
}

void daybreak_init(void)
{
    reg(16,0x11);            /* two 64 x 64 planes */
    reg(5,0x5c);             /* sprites at B800 */
    reg(13,0x2f);            /* row scroll at BC00 */
    vram_clear(0xbc00,1024);
    reg(11,2);
    reg(12,0x89);            /* shadow and highlight */
    vram(32,day_sprites,sizeof day_sprites);
    vram(256*32,day_strips,sizeof day_strips);
    vram(512*32,day_cloud,680*32);
    surface_tiles(day_tide);
    vram(1408*32,day_corona,sizeof day_corona);
    vram(0xef80,day_sky+1984,2176);
    vram(0xd000,day_stars+2048,2048);
    vram_clear(0xd800,1536);
    cram(0,day_palette,128);
    configure();
}

void daybreak_draw(u16 t)
{
    Camera v;
    Flight p;
    u16 playing=flight(&p,t);
    u16 yaw=(3*t+(wave(t>>1)>>2))&1023;
    v.even=SUN.map[0];
    v.odd=SUN.map[1];
    v.cosine=day_turn[(yaw+256)&1023];
    v.sine=day_turn[yaw];
    v.u=0x8000+(((s32)v.sine*p.radius+(s32)v.cosine*p.side)>>7);
    v.v=0x8000-(((s32)v.cosine*p.radius-(s32)v.sine*p.side)>>7);
    v.focus=day_focus+p.height*28;
    if (p.pitch<112) {
        v.last=(111-p.pitch)>>2;
        day_project(&v);
    }
    SUN.offset[0]=272-p.pitch;
    SUN.offset[1]=268-p.pitch;
    u16 sparks=(pulse(t)+(t>>2))&3;
    if(playing && trail>=6) sparks|=0x8000;
    day_shimmer(SUN.sat+10,p.pitch>=112?0:p.pitch+240,p.sun+96,t,sparks);
    manta(SUN.sat,&p,t,playing);
    eclipse(SUN.sat+50,&p,t);
    darken(t);
    if(t<=32) {
        open_sea(t);
    } else if(p.pitch<112) {
        vram(0xd800,SUN.map[0],((v.last+2)>>1)*128);
        if(v.last) vram(0xf800,SUN.map[1],((v.last+1)>>1)*128);
    }
    s16 stars=-(s16)(t>>1);
#if LINK_CODA
    /* Ease both depths onto the same eight-pixel grid before switching
       the map halves. The old stars are still moving over the cloud. */
    if(t>=736) {
        stars=t<752?368-(s16)t:-384;
        SUN.offset[0]-=t<752?(t-736)>>2:4;
    }
#endif
    if(p.pitch>48) pan_rows(0xbc00,SUN.sky,stars,112+p.pitch);
    vsram(0,SUN.offset,4);
    pan_rows(0xbc02,SUN.pan,p.sun-251,116+p.pitch);
    vram(0xb800,SUN.sat,sizeof SUN.sat);
    cram(0,day_palette+64*((grade(t)<<2)+(pulse(t)>>6)),128);
    if(incoming && t>=36) upper_sky();
#if LINK_CODA
    if(t>=704) orbit_climb(outbound++,t,SUN.offset[1]);
#endif
#ifdef DAYBREAK_CHECK
    buffer->pose=p;
    buffer->time=t;
    buffer->level=shadow;
    buffer=(buffer==(Probe *)work)?buffer+1:(Probe *)work;
#endif
}
