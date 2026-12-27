/* UNDERTOW, bars 48 through 59. Three reflecting spheres in a moving sea.

   Units are screen pixels. Camera is orthographic along -Z. On a sphere
   with radius R a primary hit at radial offset rho has reflected direction
   (sin(theta)*cos(phi), sin(theta)*sin(phi), cos(theta)), with
   rho = R*sin(theta/2). Rotate about Z so that the target sphere's centre
   is at (D,0,Z) = L*(sin(alpha),0,cos(alpha)). In a plane perpendicular
   to an outgoing ray, the miss vector from the centre of that sphere is

     p = D*sin(phi)
     q = rho + D*cos(theta)*cos(phi) - Z*sin(theta)
       = rho + L*sin(alpha-theta) - cos(theta)*D*(1-cos(phi)).

   The assembly loop evaluates T*T-p*p-q*q against a radius T. Its sign
   selects the material and its value is the squared half-chord. Opposite
   azimuths give identical depths. If this ray hits the other sphere,
   the half-chord, rho and q also give a test for a return to the
   original sphere. See README.md for the second reflection.
*/
#include "md.h"
#include "optics_data.h"
#include "shards.h"

typedef struct {
    u8 *centre;
    const s16 *axis, *delta, *aperture;
    const u8 *metal, *undo;
    u16 count,centre_step;
} Cast;

typedef OpticPiece Sprite;

typedef struct {
    u16 scroll[224*2];
    Sprite sat[67];
} Picture;

typedef struct {
    OpticShards glass;
    u8 moon[sizeof optic_sky0], orb[2][sizeof optic_sky1];
#ifdef OPT_CHECK_RAYS
    u8 previous[12288];
#endif
    Picture picture[3];
    u16 page,prepared;
    s16 turn;
} Sea;

#define SEA (*(Sea *)work)
_Static_assert(sizeof(Sea) <= sizeof(work), "sphere scratch exceeds work area");
_Static_assert(sizeof(Cast) == 28, "cast structure does not match trace.s");
_Static_assert(!(MOON_COLS&63) && !(ORB_COLS&3), "fractional meridian scale");

typedef struct {
    u16 phi, alpha, d;
    s16 x,y;
} Satellite;

typedef struct {
    s16 x,y, roll;
    Satellite s[2];
} Pose;

_Static_assert(sizeof(Pose)==26, "assembly expects a 26-byte pose");

extern void optic_cast_moon(Cast *c);
extern void optic_clear_moon(Cast *c);
extern void optic_cast_orb(Cast *c);
extern void optic_clear_orb(Cast *c);
extern void optic_north(const u8 *atlas, u8 *tile);
extern void optic_south(const u8 *atlas, u8 *tile);
extern void optic_small(const u8 *atlas, u8 *tile);
extern void optic_tide(u16 *out, const s16 *waves, s16 bg, s16 fg, s16 x, s16 dx);
extern void optic_bodies(Sprite *sat, const Pose *pose, u16 base, s16 ripple);
extern void optic_dust(Sprite *sat, const s16 *drift, u16 y, u16 phase, u16 attr);

#ifdef OPT_PROFILE
volatile u16 opt0,opt1,opt2,opt3,opt4,opt5,opt6,opt7,opt8,opt9,optt;
static inline u16 stamp(void)
{
    u16 v=(u16)vtimer;
    u16 y=VLINE;
    /* Return scanlines since this draw began at the vertical IRQ. */
    return (v-optt)*262 + (y>=224 ? y-224 : y+38);
}
#define PROBE(n) (opt##n=stamp())
#else
#define PROBE(n) ((void)0)
#endif

#ifdef OPT_CHECK_RAYS
/* Distinct half-transparent bytes for an independent double-precision
   comparison. The production cartridge contains neither masks nor probes. */
#define MARKER(name,number,tag) \
    static const u8 name[sizeof optic_nested##number + sizeof optic_metal##number] = { \
        [0 ... sizeof optic_nested##number-1]=0x10*tag, \
        [sizeof optic_nested##number ... sizeof(name)-1]=tag}
MARKER(check_cold,2,2);
MARKER(check_hot,1,1);
MARKER(check_moon,0,3);
volatile Pose optic_check_pose;
volatile u16 optic_check_time;
volatile u16 optic_check_stick;
const u8 *volatile optic_check_buffer;
const Picture *volatile optic_check_picture;
#endif

static inline s16 scale(s16 x, s16 y) { return ((s32)x*y)>>8; }
static inline s16 sin1(u16 x) { return optic_sine[x&1023]; }
static inline s16 cos1(u16 x) { return optic_sine[(x+256)&1023]; }

static inline void place(Satellite *s, s16 x, s16 y, u16 phi, s16 alpha)
{
    if (alpha < OPT_ELEV) alpha = OPT_ELEV;
    if (alpha > OPT_FULL/2-OPT_ELEV) alpha = OPT_FULL/2-OPT_ELEV;
    u16 d = optic_radius[alpha];
    s->d = d;
    s->alpha = alpha;
    s->phi = phi&1023;
    s->x = x + scale(d,cos1(phi));
    s->y = y + scale(d,sin1(phi));
}

typedef struct { s16 level,bend; } Voice;

static Voice control(u16 t)
{
    /* Stay centred while the mesh dissolves, and ease back onto the
       exact bearing needed for the score's last shattering downbeat. */
    s16 level=solo_level;
    if(!level || (u16)(t-9)>=1087) return (Voice){0,0};
    s16 bend=solo_bend;
    s16 edge=t<552?t-8:1096-t;
    if(level>edge*2) level=edge*2;
    if(bend>level) bend=level;
    if(bend<-level) bend=-level;
    return (Voice){level,bend};
}

static __attribute__((noinline)) void orbit(Pose *p, u16 t, s16 turn)
{
    u16 a,b;
    s16 da,db;
    s16 x = 160 + scale(18,sin1(t*2)) + (cos1(t*5)>>6);
    s16 y = 105 + scale(6,sin1(t*3+80));
    if (t<384) {
        /* Call on one side, then its reflected answer. */
        a = 512 + (((u32)t*43691)>>14);
        b = a+512 + (sin1(4*t)>>3);
        a += (sin1(t*8)>>3)+turn;
        b -= turn;
        da = 320 + scale(165,sin1(a));
        db = 320 + scale(151,sin1(b));
    } else if (t<768) {
        /* Counter-rotation and three transits, one sphere in front and
           the other behind the principal sphere. */
        u16 j = t-384;
        u16 angle=4*j+turn;
        a = 512 + angle + (sin1(j*8)>>3);
        b = 1024 - angle + (sin1(j*8)>>3);
        s16 pan=sin1(angle);
        s16 slope=pan;
        if (slope<0) slope=-slope;
        /* Travel with the narrow side of each transit. The square of
           the opening goes to rest as the two satellites spread. */
        x+=((s32)pan*slope)>>10;
        da = 273 - scale(125,slope) + (cos1(j*8)>>4);
        db = 367 + scale(125,slope) - (cos1(j*8)>>4);
    } else {
        /* Sixteenths over a double-speed, slightly elliptical whirl. */
        u16 j=t-768;
        a = (((u32)j*43691)>>13) + (sin1(j*16)>>4);
        b = a + 512 + (sin1(j*8)>>3);
        a+=turn;
        b-=turn;
        da = 314 + scale(167,sin1(a));
        db = 314 + scale(167,sin1(b));
    }
    p->x = x;
    p->y = y;
    p->roll = sin1(3*t+2*turn)>>5;
    place(p->s, x, y, a, da);
    place(p->s+1, x, y, b, db);
    /* Translate the whole rig, preserving the relative vectors used
       by both reflection tests as the player swings a lens overhead. */
    if(turn || solo_level) {
        s16 top=p->s[0].y<p->s[1].y?p->s[0].y:p->s[1].y;
        if(top<28) {
            s16 offset=28-top;
            p->y+=offset;
            p->s[0].y+=offset;
            p->s[1].y+=offset;
        }
    }
}

static inline void aim_moon(Cast *c, const Satellite *s, s16 roll, const u8 *metal)
{
    /* Only forward-facing rays in the target cone need testing. */
    u16 alpha = s->alpha;
    s16 phi = ((s->phi*(MOON_COLS/64)+4)>>3) + 2*roll;
    if (phi<0) phi+=2*MOON_COLS;
    if (phi>=2*MOON_COLS) phi-=2*MOON_COLS;
    u16 cone=moon_extent[alpha-OPT_ELEV+(phi>=MOON_COLS ? OPT_EXTENTS : 0)];
    u16 first=cone>>8;
    u16 row = first + (phi >= MOON_COLS ? MOON_ROWS : 0);
    u16 theta = first*MOON_STEP + moon_aim[phi+16-2*roll+(phi>=MOON_COLS?32:0)];
    u16 start = (first+2)*MOON_COLS + ((phi+1)>>1);
    c->centre = SEA.moon + start;
    c->axis = moon_axis + (OPT_ZERO + alpha - theta);
    c->delta = moon_delta + row*(MOON_STRIDE/2) + OPT_Q_BINS+1;
    c->aperture = moon_aperture + ((s->d-OPT_MIN_D)*2+(phi&1))*MOON_APERTURE+1;
    c->metal = metal;
    c->undo = optic_sky0 + start;
    c->count = (u8)cone;
    c->centre_step=1-(phi&1);
}

static inline void trace_moon(Cast *c, const Satellite *s, s16 roll, const u8 *metal)
{
    aim_moon(c,s,roll,metal);
    optic_cast_moon(c);
}

static inline void aim_orb(Cast *c, const Satellite *s, u16 side)
{
    s16 alpha = OPT_FULL/2 - s->alpha;
    u16 phi = ((((s->phi+512)&1023)*(ORB_COLS/4))+64)>>7;
    if(phi>=2*ORB_COLS)phi-=2*ORB_COLS;
    u16 cone=orb_extent[alpha-OPT_ELEV+(phi>=ORB_COLS ? OPT_EXTENTS : 0)];
    u16 first=cone>>8;
    u16 row = first + (phi >= ORB_COLS ? ORB_ROWS : 0);
    u16 theta = first*ORB_STEP + orb_aim[phi];
    u16 start = (first+2)*ORB_COLS + ((phi+1)>>1);
    c->centre = SEA.orb[side] + start;
    c->axis = orb_axis + (OPT_ZERO + alpha - theta);
    c->delta = orb_delta + row*(ORB_STRIDE/2) + OPT_Q_BINS+1;
    c->aperture = orb_aperture + ((s->d-OPT_MIN_D)*2+(phi&1))*ORB_APERTURE+1;
    c->metal = optic_metal0;
#ifdef OPT_CHECK_RAYS
    c->metal = check_moon + sizeof optic_nested0;
#endif
    c->undo = (side ? optic_sky2 : optic_sky1) + start;
    c->count = (u8)cone;
    c->centre_step=1-(phi&1);
}

static inline void trace_orb(Cast *c, const Satellite *s, u16 side)
{
    aim_orb(c,s,side);
    optic_cast_orb(c);
}

static void release_glass(Sprite *sat, u16 t)
{
    /* The fill knocks the 24 pieces out of their common projection.
       Keep the same vertical magnification for every piece, so adjacent
       32-pixel rows separate and the line sprite budget cannot grow. */
    s16 magnify = 6+((3*t*t)>>3);
    s16 shear = wave(t*19)>>5;
    for (u16 i=0; i<3; i++) sat[i].y=0;
    for (u16 i=27; i<43; i++) sat[i].y=0;
    for (u16 i=3; i<27; i++) {
        s16 dx=sat[i].x-272,dy=sat[i].y-224;
        s16 x=sat[i].x + scale(dx,magnify) + (dy&32 ? shear : -shear);
        s16 y=sat[i].y + scale(dy,magnify);
        sat[i].x = x<1 || x>511 ? 1 : x;
        sat[i].y = (u16)y>383 ? 0 : y;
    }
}

#if LINK_FRACTURE
#include "fracture/bridge.h"
#define OUTGOING (*(Picture *)(work+FR_OUTGOING))
_Static_assert(OPT_NTILES<=719, "leave tiles 1488..1535 for the broken mirror");
_Static_assert(sizeof(Sea)<=FR_RELAY, "relay overlaps final ray draw");
_Static_assert(FR_OUTGOING+sizeof(Picture)<=FR_RELAY, "picture overlaps relay");
#else
static void keep_glass(u16 t)
{
    OpticShards *s=&SEA.glass;
    const Sprite *sat=SEA.picture[2].sat+3;
    u16 base=1+SEA.page*384;
    for (u16 i=0; i<24; i++) {
        s->sat[i]=sat[i];
        s->sat[i].pattern-=base;
    }
    memcpy(s->pal,optic_pal + 64*(16+(pulse(t)>>5)),sizeof s->pal);
    s->tick=vtimer;
    s->marker=OPTIC_MARK;
}
#endif

static void cracks(u16 *scroll,u16 t)
{
    /* A short train of horizontal shocks running down through the water. */
    s16 line=wave(t*7)>>4;
    for (u16 y=0;y<224;y+=8) {
        s16 r=scale(line,wave(y*11+t*4));
        if (y&32) r>>=2;
        for (u16 j=0;j<16;j++) *scroll++ +=r;
    }
}

static void refract(Picture *picture,u16 t)
{
    /* The next scroll table and its flotilla of glints are independent
       of the pad. Prepare them together in the previous triple's slack. */
    u16 theme=t<384?0:t<768?1:2;
    optic_dust(picture->sat+43,optic_drift+(t&255),theme==2?-3*t:-(t>>1),
               (t>>2)+(pulse(t)&15),0xc7e8+theme*8);
    optic_tide(picture->scroll, optic_ripple+(t&255), -(t>>1), -(t>>3),
               (32<<8)+(sin1(t*2)<<3), sin1(t*3)>>1);
}

static void display(Picture *picture, const Pose *pose, u16 t, u16 page)
{
    Sprite *sat=picture->sat;
    u16 base=1+page*384;
    u16 theme=t<384?0:t<768?1:2;
    u16 beat=pulse(t);
    u16 level=beat>>5;
    u16 bar=((u32)t*683)>>16;
    u16 j=t-bar*96;
    const u8 *lights=optic_lamps+((theme*96+j)<<1);
    u16 side=pose->s[0].x>pose->s[1].x;
    sat[0]=(Sprite){pose->y+76+pose->roll,0x0501,
                    0xc7c0+(level<<2),pose->x+76-pose->roll};
    for(u16 i=0;i<2;i++) {
        const Satellite *s=pose->s+i;
        u16 glow=lights[side^i];
        sat[1+i]=(Sprite){s->y+106,2+i,0xc7e0+glow,s->x+104};
    }
    optic_bodies(sat+3,pose,base,wave(t*3)>>6);
    if (t>=1104) release_glass(sat,t-1104);
    if(picture!=SEA.picture || SEA.prepared!=t) refract(picture,t);
    if (t>1104) cracks(picture->scroll,t-1104);
    vram(HSCROLL,picture->scroll,896);
    vram(SAT,sat,67*8);
    Voice v=control(t);
    u16 p=optic_keyrow[v.level];
    if(p) {
        /* At full strength all three backgrounds converge. Reuse their
           three palette slots for the shimmer of the bass. */
        s16 h=optic_pitch[v.bend+32];
        if(p==12) theme=level>=5?2:level>=2;
        u16 index=15*theme+p+h-4;
        cram(0,optic_keys+index*64,128);
    } else cram(0,optic_pal + 64*(theme*8+level),128);
}

#if LINK_OPTICS
#include "arrival.h"
#endif

void optics_init(void)
{
#if LINK_OPTICS
    optic_joined=0;
#endif
    period = 3;
    memcpy(SEA.moon,optic_sky0,sizeof optic_sky0);
    memcpy(SEA.orb[0],optic_sky1,sizeof optic_sky1);
    memcpy(SEA.orb[1],optic_sky2,sizeof optic_sky2);
    SEA.glass.marker=0;
    memset(SEA.glass.texture,0,sizeof SEA.glass.texture);
#ifdef OPT_CHECK_RAYS
    memset(SEA.previous,0,sizeof SEA.previous);
#endif
    SEA.page = 1;
    SEA.turn = 0;
    SEA.prepared = 65535;
    vram(PLANE_B,optic_back,4096);
    vram(PLANE_A,optic_front,4096);
    vram(0xf800,optic_stars,sizeof optic_stars);
    vram(769*32,optic_tiles,(OPT_NTILES>767?767:OPT_NTILES)*32);
#if OPT_NTILES > 767
    vram(0xd000,optic_tiles+767*32,(OPT_NTILES>895?128:OPT_NTILES-767)*32);
#endif
}

void optics_draw(u16 t)
{
#if LINK_OPTICS
    if(optic_joined && !t) {
        open_glass();
        return;
    }
#endif
#ifdef OPT_PROFILE
    optt=(u16)vtimer;
#endif
    PROBE(0);
    Pose p,q;
    Cast a,b,small[2];
    if (t>1104) {
        /* The glass has broken. Every shard keeps its last ray sample and
           its own sprite transform for all three 60 Hz subframes. */
        orbit(&p,1104,0);
#if LINK_FRACTURE
        if (period==1) {
            display(&OUTGOING,&p,t,RELAY.page);
            fracture_fall(t-1104,OUTGOING.scroll,OUTGOING.sat+3);
            return;
        }
#endif
        for (u16 i=0;i<3;i++) {
            display(SEA.picture+i,&p,t+i-2,SEA.page);
            if (i<2) slice_async();
        }
#if LINK_FRACTURE
        /* Finish the current triple first. Each subsequent field gets
           its own draw and a portion of the shutter's working set. */
        RELAY.page=SEA.page;
        RELAY.texture=SEA.glass.texture;
#ifdef OPT_CHECK_RAYS
        if (SEA.page) RELAY.texture=SEA.previous;
#endif
        RELAY.marker=RELAY.phase=RELAY.row=RELAY.etch=0;
        period=1;
#else
        keep_glass(t);
#endif
        return;
    }
#ifdef OPT_CHECK_RAYS
    u16 stick=solo_level*256+(u8)solo_bend;
#endif
    Voice voice=control(t);
    /* Cast at the new bearing. Interpolate the two preceding video
       fields from the previous cast to hold the orbit at display rate. */
    s16 turn=voice.level+voice.bend*2;
    s16 step=((turn-SEA.turn)*85+128)>>8;
    orbit(&p,t,turn);
    u16 page = SEA.page^1;
    u16 dest = 32+page*12288;
    u8 *texture=SEA.glass.texture;
#ifdef OPT_CHECK_RAYS
    /* Let a host inspect the completed buffer even if the core has
       already begun the following frame's sprite gather. */
    if (page) texture=SEA.previous;
#endif
    for (u16 i=0;i<2;i++) {
        trace_orb(small+i,p.s+i,i);
        optic_small(SEA.orb[i]+2*ORB_COLS,texture+8192+2048*i);
    }
    PROBE(1);
#if LINK_OPTICS
    if(optic_joined) vram(0xfe00,optic_stars+1536,512);
#endif
    vram(dest+8192,texture+8192,4096);
    orbit(&q,t>1?t-2:0,SEA.turn+step);
    display(SEA.picture,&q,t>1?t-2:0,SEA.page);
    PROBE(2);
    slice_async();

    PROBE(3);
#ifdef OPT_CHECK_RAYS
    trace_moon(&a,p.s,p.roll,check_hot+sizeof optic_nested1);
    trace_moon(&b,p.s+1,p.roll,check_cold+sizeof optic_nested2);
#else
    trace_moon(&a,p.s,p.roll,optic_metal1);
    trace_moon(&b,p.s+1,p.roll,optic_metal2);
#endif
    PROBE(4);
    optic_north(SEA.moon+2*MOON_COLS+p.roll,texture);
    PROBE(5);
#if LINK_OPTICS
    if(optic_joined) {
        vram(1451*32,optic_tiles+682*32,32*32);
        optic_joined=0;
    }
#endif
    vram(dest,texture,3584);
    orbit(&q,t?t-1:0,turn-step);
    display(SEA.picture+1,&q,t?t-1:0,SEA.page);
    PROBE(6);
    slice_async();

    PROBE(7);
    optic_south(SEA.moon+2*MOON_COLS+p.roll,texture+3584);
    optic_clear_moon(&a);
    optic_clear_moon(&b);
    optic_clear_orb(small);
    optic_clear_orb(small+1);
    PROBE(8);
    vram(dest+3584,texture+3584,4608);
    display(SEA.picture+2,&p,t,page);
    SEA.turn=turn;
    SEA.page=page;
    /* The first batch was consumed before the second was submitted.
       Fill its free scroll table while the third bank is ready. PAL
       occasionally needs another score tick and recomputes the table. */
    if(t<1104) {
        refract(SEA.picture,t+1);
        SEA.prepared=t+1;
    }
#ifdef OPT_CHECK_RAYS
    optic_check_buffer=texture;
    optic_check_pose=p;
    optic_check_picture=SEA.picture;
    optic_check_stick=stick;
    /* Publish the descriptor last. A PAL core can return mid-copy. */
    optic_check_time=t;
#endif
    PROBE(9);
}
