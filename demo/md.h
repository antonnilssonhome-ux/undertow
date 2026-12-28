#ifndef UNDERTOW_MD_H
#define UNDERTOW_MD_H

typedef unsigned char u8;
typedef signed char s8;
typedef unsigned short u16;
typedef signed short s16;
typedef unsigned long u32;
typedef signed long s32;

/* All lengths and VDP addresses are in bytes. Map entries use tile numbers. */
#define PLANE_A 0xc000
#define PLANE_B 0xe000
#define SAT     0xf000
#define HSCROLL 0xf400
#define MD_RGB(r,g,b) (((b)<<9)|((g)<<5)|((r)<<1))
#define MD_TILE(p,i)  (((p)<<13)|(i))
#define VDP16 (*(volatile u16 *)0xc00000)
#define VDP32 (*(volatile u32 *)0xc00000)
#define CTRL16 (*(volatile u16 *)0xc00004)
#define CTRL32 (*(volatile u32 *)0xc00004)
#define HV16 (*(volatile u16 *)0xc00008)
#define VLINE (*(volatile u8 *)0xc00008)

/* Shared by mutually exclusive scenes. Contents unspecified on scene entry. */
extern u8 work[51200] __attribute__((aligned(4)));
extern const s16 sin256[256];     /* amplitudes -256..256 */
extern const u8 music_pulse[12288]; /* kick in the high nibble, accents in low */
extern u16 scene_start;            /* song tick at local t=0 */
extern u16 scene_length;           /* length in 60 Hz ticks */
extern u16 period;                 /* set to 1, 2 or 3 in init, defaults to 1 */
extern volatile u32 vtimer;        /* hardware VBlanks since boot */
extern volatile u16 buttons;       /* Start A C B Right Left Down Up, bit 7..0 */
extern volatile u16 lead_input;    /* played or looped B, Up and Down */
extern volatile u16 riff_on;       /* Up+Start latches two bars, Down+Start clears */
extern volatile u16 solo_level;    /* B pressure, 0..32, +8 on, -2 off */
extern volatile s16 solo_bend;     /* B with Up or Down, +/-4 per refresh, within +/-solo_level */
extern u16 is_pal;
static inline s16 wave(u16 a) { return sin256[(u8)a]; }
static inline s16 cosine(u16 a) { return sin256[(u8)(a+64)]; }
static inline u8 pulse(u16 t) { return music_pulse[scene_start+t]; }

/* In init these take effect immediately with the display off. During draw
   they are queued until presentation. Data must stay live and even aligned.
   Up to 48 DMA transfers and 16 register writes per batch. Reg writes land
   after all DMA, before the next visible line. Auto-increment returns to 2. */
void vram(u16 addr, const void *src, u16 bytes);
void vram_clear(u16 addr, u16 bytes);
void vram_clear_step(u16 addr, u16 bytes, u16 step);
void vram_step(u16 addr, const void *src, u16 bytes, u16 step);
void cram(u16 addr, const void *src, u16 bytes);
void vsram(u16 addr, const void *src, u16 bytes);
void reg(u16 index, u16 value);
/* Flush a partial batch on the next VBlank, then continue the same draw.
   For example, period=3 permits two calls to slice() and a final batch. */
void slice(void);
/* Like slice, but return as soon as the batch has been submitted. Do not
   modify the source until the following VBlank has consumed it. */
void slice_async(void);
extern volatile u16 pending;       /* zero once the last batch has gone out */
/* Optional H-interrupt handler. Must preserve any registers it uses and
   return via rte. Request with reg(0,0x14) in init. Arm R10 in the
   scan_start callback at reveal. Otherwise a masked interrupt can
   remain pending and consume the first row during vertical blank. */
void set_hint(void (*handler)(void));
/* Swap a RAM table at the same instant as the rest of the picture. */
void raster(const void *table);
extern const void * volatile scan_data;
void set_scan_start(void (*handler)(void));
void *memcpy(void *dst, const void *src, unsigned int len);
void *memset(void *dst, int value, unsigned int len);

void music_init(void);
void music_tick(u16 tick);
void geometry_init(void);
void geometry_draw(u16 t);
void optics_init(void);
void optics_draw(u16 t);
#endif
