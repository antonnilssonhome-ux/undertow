#ifndef UNDERTOW_FX_H
#define UNDERTOW_FX_H
#include "md.h"

#define HI 0x8000
#define HF 0x0800
#define VF 0x1000
#define P0 0
#define P1 0x2000
#define P2 0x4000
#define P3 0x6000
#define SHAPE(w,h) ((((w)-1)<<10)|(((h)-1)<<8))
#define FULL 0xeee
#define BLANK 0
typedef struct { u16 y, link, tile, x; } Sprite;
static inline void spr(Sprite *s, u16 i, s16 x, s16 y, u16 tile, u16 size)
{
    s[i].y = y+128;
    s[i].link = size | (i+1);
    s[i].tile = tile;
    s[i].x = x+128;
}
static inline void sat(Sprite *s, u16 n)
{
    if (!n) { s[0].y=0; s[0].link=0; n=1; }
    s[n-1].link &= 0xff00;
    vram(SAT,s,n*8);
}
static inline u16 lo(u16 x,u16 y) { return x < y ? x : y; }
static inline u16 hi(u16 x,u16 y) { return x > y ? x : y; }
static inline s16 mag(s16 x) { return x < 0 ? -x : x; }
static inline s32 product(s16 a, s16 b)
{
    s32 p;
    __asm__ ("muls.w %2,%0" : "=d"(p) : "0"(a), "d"(b) : "cc");
    return p;
}
static inline s16 mul8(s16 a, s16 b) { return product(a,b)>>8; }
static inline s16 mul16(s16 a, s16 b) { return product(a,b)>>16; }
static inline s16 div_s(s32 n, s16 d)
{
    __asm__ ("divs.w %1,%0" : "+d"(n) : "d"(d) : "cc");
    return n;
}
static inline u16 div_u(u32 n, u16 d)
{
    __asm__ ("divu.w %1,%0" : "+d"(n) : "d"(d) : "cc");
    return n;
}
static inline s16 limit(s16 n,s16 a,s16 b) { return n<a ? a : n>b ? b : n; }
/* Fade the live gesture away before a cut. Positive bend lifts pitch.
   The same function works from either side of the zero crossing. */
static inline s16 playing_bend(s16 level)
{
    return limit(solo_bend,-level,level);
}
static inline u16 dim(u16 c, u16 level)
{
    /* level 0..16. Set each component to the nearest DAC step. */
    u16 rb = c & 0xe0e, g = (c>>4) & 14;
    return (((product(rb,level)+0x1010)>>4)&0xe0e) | ((product(g,level)+16)&0xe0);
}
static inline u16 wash(u16 c,u16 level) { return FULL ^ dim(FULL^c,16-level); }
void tint(u16 *out,const u16 *in, u16 count,s16 level);
extern const u32 lights[10][8];
void lights_load(u16 base);
typedef struct {
    u16 palette[64], map[32][64], base, bytes;
    u8 tiles[];
} Plate;
void paint(const Plate *p, u16 plane);
extern void line_reset(void);
extern void line_irq(void);
extern const u8 root8[65536];
static inline void stream_lines(void)
{
    set_hint(line_irq);
    set_scan_start(line_reset);
    reg(0,0x14);
}
#endif
