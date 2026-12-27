/* UNDERTOW, bars 60..63. A twelve-blade shutter looking back at the diver. */
#include "md.h"
#include "optics/shards.h"
#include "fracture_data.h"
#include "rim.h"

typedef const u16 *Row;
typedef OpticPiece Sprite;
typedef struct {
    u16 lens[(FR_OLD - FR_LENS) * 16];
    s16 rings[FR_RADIUS];
    u32 strips[224];
    s16 columns[40];
    Sprite sat[48];
    Sprite glass[24];
    u16 count;
    Row bank[FR_HEIGHT][32][4];
} Camera;
typedef struct {
    s16 t, bar, k, step, jerk, side, low, high;
    s16 x, y, open, scale, turn, warp;
    s16 shake, fold, face, power, split;
    s16 lean, lift, metal;
} Pose;

#define CAM (*(Camera *)work)
_Static_assert(sizeof(Camera) <= sizeof(work), "camera exceeds 68K scratch");
_Static_assert(FR_HEIGHT == 80 && FR_RADIUS == 74 && FR_PITCH == 40,
               "render.s requires 80 rows of 40 texels and 74 output radii");
_Static_assert(FR_PIECES <= 24, "sprite list capacity");
extern void fr_prepare(void *bank, const u16 *base, u16 rows);
extern void fr_turn(u16 *out, const s16 *rows, const void *bank);
extern void fr_position(s16 *out, const u16 *ripples, u16 scale, u16 rotation, u16 hole);
extern void fr_lines(u32 *out, const u32 *base, const u16 *displacement,
                     const u16 *slope, u16 amplitude, s16 split, s16 lean);

/* Keep these fixed-point operations on the 68000's word instructions. */
static inline s32 product(s16 a, s16 b)
{
    s32 q;
    __asm__("muls.w %2,%0" : "=d"(q) : "0"(a), "d"(b) : "cc");
    return q;
}

static inline s16 scale(s16 x, s16 y) { return product(x,y) >> 8; }

static inline u32 divmod(u16 n, u16 d)
{
    u32 q=n;
    __asm__("divu.w %1,%0" : "+d"(q) : "d"(d) : "cc");
    return q;
}

/* Leave the hot stages as separate functions. The compiler otherwise
   spills almost every camera coordinate throughout the sprite loop. */
static __attribute__((noinline)) void control(Pose *p, u16 t)
{
    s16 b = ((u32)t * 683) >> 16;
    u16 k = t - b*96;
    u16 beat = pulse(t);
    static const u16 divisors[4] = {12, 6, 4, 3};
    u16 rate = divisors[b];
    u32 gate = divmod(k,rate);
    u16 step = gate;
    s16 jerk = 16 - (u16)divmod((gate>>16)*16,rate);
    if (b == 3 && (step & 7) >= 6) jerk >>= 1;
    s16 side = step & 1 ? -1 : 1;
    s16 low = beat >> 4, high = beat & 15;
    p->t=t; p->bar=b; p->k=k; p->step=step; p->low=low; p->high=high;
    p->jerk=jerk; p->side=side; p->split=0;
    s16 stop=jerk>10 ? jerk-10 : 0;
    if (b == 0) {
        p->x = (wave(k*3)>>4) + side*(stop>>1);
        p->y = wave(k*4)>>5;
        p->turn = k*2 + step*2;
        p->open = 8 + (wave(k*3)>>5) + (low>>1);
        p->scale = (k < 24 ? 437-k*7 : 269) + (wave(k*3)>>4) + low;
        p->warp = 0;
        p->shake = stop*2;
        p->fold = 95 - (k>>1);
        p->face = k < 72 ? 0 : (k-72)>>2;
    } else if (b == 1) {
        p->x = side*(jerk>>2);
        p->y = 0;
        p->turn = -k*3 - step*2;
        p->open = 5 + ((wave(k*5)+256)>>5) + (low>>1);
        /* There are eight hits per full cycle here. At each beat the two
           copies pass through one another and become a single aperture. */
        s16 spread = scale(wave((u16)divmod(k*16,3)), k<48 ? 47 : 63);
        p->scale = 267 + (spread < 0 ? -spread : spread)*2;
        p->warp = k >= 66 && k < 84;
        p->shake = stop;
        p->split = spread;
        p->fold = 41 + ((wave(k*3)+256)>>4);
        p->face = 8;
    } else if (b == 2) {
        p->x = (product(wave(k*4),96-k)>>9) + side*(jerk>>2);
        p->y = product(wave(k*3+11),96-k)>>10;
        p->turn = k + (k*k>>6) + step;
        p->open = k < 52 ? 24 + (wave(4*k)>>4) - (jerk>>1) : k-43;
        p->scale = 261 + (wave(k*3)>>3) + high;
        p->warp = k < 36;
        p->shake = stop;
        p->fold = k<48 ? 39-(k>>2) : (96-k)>>1;
        p->face = 8 + (k>>3);
    } else {
        p->x = k<60 ? side*(jerk>>2) : 0;
        p->y = k<60 ? wave(k*6)>>5 : 0;
        p->turn = -3*k - step;
        p->open = k < 48 ? 21-(k>>2) : 6;
        p->scale = k < 48 ? 256+(wave(5*k)>>3) : 256+2*product(k-48,k-48);
        p->warp = k >= 24 && k < 54;
        p->shake = stop>>1;
        p->fold = 12 + (wave(k*5)>>5);
        p->face = k < 48 ? 20 : 21 + ((k-48)>>3);
    }
    p->power = low>>3;
    p->metal = b;
    p->lean = p->lift = 0;
    s16 level = solo_level;
    if (level) {
        /* Tip the whole dial, including the stationary engraving. Let it
           settle back on the pupil before the sixteen tiles reassemble. */
        s16 bend = solo_bend;
        if (level > 364-t) level = 364-t;
        if (bend > level) bend = level;
        if (bend < -level) bend = -level;
        p->lean = (product(wave(t*3),level)>>9) + (bend>>1);
        p->lift = bend>>1;
        p->open += (level+bend)>>2;
        if (p->open>52) p->open=52;
        p->scale += (level+bend)>>1;
        p->turn += (level+bend)>>1;
        if (level>=24) p->metal = 12 + ((bend+36)>>3);
        else p->metal += (level>>3)*4;
    }
}

static __attribute__((noinline)) void shutter(const Pose *p)
{
    /* A table step is 11/256 of a cycle. 117*11 mod 256 advances the
       ripple by seven phase units per tick. The last 74 entries are flat. */
    const u16 *ripples = fr_cone + (p->warp ? (u8)(p->k*117) : 330);
    fr_position(CAM.rings, ripples, p->scale, p->turn, p->open);
    fr_turn(CAM.lens, CAM.rings, CAM.bank[40]);
    vram(FR_LENS*32, CAM.lens, sizeof(CAM.lens));
}

static __attribute__((noinline)) void interference(const Pose *p)
{
    u32 base[4];
    s16 t = p->t, drift = p->fold;
    s16 tear = p->shake;
    s16 tilt = p->side * (p->bar>1 ? p->jerk>>1 : p->jerk);
    if (p->bar==2 && p->k>=64) tilt>>=1;
    s16 lx = p->x, ly = p->y-p->lift;
    s16 vx = wave(t*3), vy = wave(t*2+37);
    /* Slope and displacement run at 7 and 5 phase units per tick,
       plus a separate 11-unit kick to the slope at each retrigger. */
    u16 az = (u8)(t*151 + p->step*91);
    u16 bz = (u8)(t*47);
    /* A bias keeps the rear offset within 0..1023, leaving bits 10..15
       free as six fractional bits of foreground rotation in fr_lines. */
    u32 v=((u32)lx<<16) + 512 + scale(vx,drift);
    base[0]=base[1]=v-tilt;
    base[2]=base[3]=v+tilt;
    base[p->step&3] += (u32)(p->side*tear)<<16;
    const u16 *slope = fr_delta + (drift<7 ? 568 : az+(drift<40?284:0));
    fr_lines(CAM.strips,base,fr_shift+bz,slope,drift,p->split,p->lean);
    s16 *vs = CAM.columns;
    /* Counter-shear in VSRAM. Sample at the centre of each 16-pixel column. */
    s16 cross = -19*p->lean + 4, delta = 2*p->lean;
    for (u16 i=0; i<20; i++) {
        s16 q = wave(i*9+t*3);
        *vs++ = -ly + (i<10?-p->split:p->split) + (cross>>3)
                    + ((i&3) == (p->step&3) ? scale(q,tear)>>1 : 0);
        *vs++ = scale(q + (vy>>1),drift)>>1;
        cross += delta;
    }
    join_rim(CAM.columns);
    vram(HSCROLL, CAM.strips, sizeof(CAM.strips));
    vsram(0, CAM.columns, sizeof(CAM.columns));
}

static Sprite *add(Sprite *s, s16 x, s16 y, u16 shape, u16 pattern)
{
    if ((u16)(x-97) > 350 || (u16)(y-97) > 254) return s;
    s->x=x;
    s->y=y;
    s->pattern=pattern;
    s->shape=(shape&0xff00) + (s-CAM.sat)+1;
    return s+1;
}

static Sprite *glints(Sprite *s, const Pose *p)
{
    s16 t = p->t;
    s16 r = (u16)divmod(67*256,p->scale);
    u16 a = (wave(t*3)>>4) - 25 - (p->lean>>1);
    s16 dx = scale(cosine(a),r), dy = scale(wave(a),r);
    s16 sep = p->split;
    if (sep) {
        s16 sy = sep<0 ? -sep : sep;
        s16 ax = (sy+dx)*p->side;
        s16 ay = ((sep<0 ? -1 : 1)*p->side)*(sy-dy);
        s=add(s,272+ax,232-ay-p->lift,0xd00,0xc000|FR_FLARE);
        s=add(s,280-ax,232+ay-p->lift,0x500,0xc000|FR_STAR);
    } else if (t<350 && (t<288 || (p->step&7)<6)) {
        s16 x=288+p->x, y=240+p->y-p->lift;
        s16 side=p->side;
        s=add(s,x-16+side*dx,y-8+dy,0xd00,0xc000|FR_FLARE);
        if (p->low || p->high>=7)
            s=add(s,x-8-side*dx,y-8-dy,0x500,0xc000|FR_STAR);
    }
    if ((t>24 && t<72) || (t>216 && t<264) || (t>293 && t<327)) {
        s16 x=272+p->x+(t<100 ? (t-48)*5 : t<280 ? (240-t)*5 : (t-310)*7);
        s16 y=176+p->y;
        s=add(s,x-24,y,   0xf00,0xe000 | FR_CAP);
        s=add(s,x-8, y+32,0xf00,0xe000 | FR_GLARE);
        s=add(s,x+8, y+64,0xf00,0xe000 | FR_GLARE);
        s=add(s,x+24,y+96,0xf00,0xf800 | FR_CAP);
    }
    return s;
}

static __attribute__((noinline)) void fragments(const Pose *p)
{
    Sprite *s = glints(CAM.sat,p);
    s16 t = p->t;
    if (t<32) {
        /* The glass from the preceding shot keeps flying across the cut. */
        s16 n=CAM.count;
        s16 r=256 + 14*t + t*t;
        const Sprite *old=CAM.glass;
        if (!n) {
            n=FR_PIECES;
            r+=455;
            old=(const Sprite *)fr_chips;
        }
        for (u16 i=0; i<n; i++) {
            s16 x=272 + scale(old[i].x-272,r);
            s16 y=224 + scale(old[i].y-224,r);
            x += y&32 ? p->shake : -p->shake;
            s=add(s,x,y,0xf00,old[i].pattern);
        }
    }
    if (t>=276) {
        const Sprite *frag=(const Sprite *)fr_chips;
        s16 mag=256 + (product(364-t,364-t)>>1);
        for (u16 i=0; i<FR_PIECES; i++) {
            s16 sx=frag[i].x-272, sy=frag[i].y-224;
            s16 x=272 + scale(sx,mag);
            s16 y=224 + scale(sy,mag);
            x += scale(wave(t*7+i*127),(364-t));
            y += scale(wave(t*3+i*37),(364-t)>>1);
            s=add(s,x,y,0xf00,frag[i].pattern);
        }
    }
    u16 count = t<32 ? 10 : t<276 ? 16 : t<330 ? 8 : 0;
    s16 phase = p->bar==1 ? -t*4 : t*3;
    s16 advance = p->bar==2 ? -6*t : 5*t;
    static const u16 chr[8] = {
        0xc000|FR_CHIP8, 0xc000|FR_CHIP16, 0xc000|FR_CHIP24, 0xc000|FR_CHIP32,
        0xe000|FR_GLASS8, 0xe000|FR_GLASS16, 0xe000|FR_GLASS24, 0xe000|FR_GLASS32
    };
    for (u16 i=0; i<count; i++) {
        u16 a = phase + 73*i;
        u16 z = (u8)(advance + i*47);
        s16 r = 62 + ((z*z)>>8);
        s16 x = 288 + p->x + scale(cosine(a),r);
        s16 y = 240 + p->y + scale(wave(a),r);
        u16 size = z>>6;
        u16 flip = ((a+64) & 128 ? 0x0800 : 0) | (a & 128 ? 0 : 0x1000);
        s16 offset = (size+1)*4;
        s=add(s,x-offset,y-offset,size*0x500,flip | chr[size+((i&1)<<2)]);
    }
    if (s==CAM.sat) *s++ = (Sprite) {0,0,0,0};
    s[-1].shape &= 0xff00;
    vram(SAT,CAM.sat,(s-CAM.sat)*8);
}

#if LINK_FRACTURE
#include "bridge.h"
_Static_assert(sizeof(Camera)<=FR_OUTGOING, "bank overlaps outgoing picture");

void fracture_prime(u16 row)
{
    if (row==FR_HEIGHT) memset(CAM.lens,0,sizeof(CAM.lens));
    else fr_prepare(CAM.bank[row],fr_steel+(4*FR_HEIGHT+row)*FR_PITCH,8);
}

void fracture_join(void)
{
    /* The six survivors keep their actual VRAM addresses. Their next
       transform starts from the coordinates of the last visible field. */
    CAM.count=0;
    if (RELAY.marker==FR_MARK && vtimer-RELAY.tick<=2) {
        memcpy(CAM.glass,RELAY.glass,sizeof RELAY.glass);
        CAM.count=6;
    }
    RELAY.marker=0;
    reg(11,7);
    reg(12,0x89);
}
#endif

void fracture_init(void)
{
    const OpticShards *old=optics_take_shards();
    Sprite saved[24];
    u16 count=0;
    if (old) {
        vram(FR_OLD*32,old->texture,sizeof old->texture);
        for (u16 i=0; i<24; i++) if (old->sat[i].y) {
            saved[count] = old->sat[i];
            saved[count++].pattern = (old->sat[i].pattern&0x1fff) + 0xc000 + FR_OLD;
        }
    }
    memcpy(CAM.glass,saved,count*sizeof(Sprite));
    CAM.count=count;
    memset(CAM.lens,0,sizeof(CAM.lens));
    fr_prepare(CAM.bank,fr_steel+4*FR_PITCH*FR_HEIGHT,FR_HEIGHT);
    const u16 *data = fr_tiles;
    u16 n = sizeof(fr_tiles);
    if (n > (FR_LENS-1)*32) {
        vram(32,data,(FR_LENS-1)*32);
        n-=(FR_LENS-1)*32;
        data+=(FR_LENS-1)*16;
        if (n>4096) {
            vram(0xd000,data,4096);
            n-=4096;
            data+=2048;
            vram(0xf800,data,n);
        } else vram(0xd000,data,n);
    } else vram(32,data,n);
    vram(PLANE_B,fr_face,sizeof(fr_face));
    vram(PLANE_A,fr_marks,sizeof(fr_marks));
    reg(11,7);
    reg(12,0x89);
}

void fracture_draw(u16 t)
{
#if LINK_SIREN
    extern void siren_focus(u16 tick,const u16 *color);
    if (t>=364) {
        siren_focus(t, fr_veil+24*32);
        return;
    }
#else
    static const u16 flat[4] = {0,0,0,0};
    if (t>=364) {
        /* The DAC cuts. The two planes now show the same unbroken eye. */
        reg(11,0);
        reg(12,0x81);
        reg(2,0x38);
        vsram(0,flat,4);
        vram(HSCROLL,flat,4);
        vram(SAT,flat,8);
        cram(0,fr_veil+24*32,64);
        return;
    }
#endif
    Pose p;
    control(&p,t);
    shutter(&p);
    interference(&p);
    fragments(&p);
    cram(0,fr_veil+p.face*32,64);
    cram(64,fr_bearing+(p.metal*2+p.power)*16,32);
    cram(96,fr_lamps+((p.bar&1)*5+(t>>1)%5)*16,32);
}
