/* UNDERTOW, 68000 half. The Z80 runs the FM chip and sample mixer. The 68000
   sends small packets after DMA. No bank window or transfer guard is needed. */
#include "../md.h"
#include "undertow_score.h"

#define PSG     (*(volatile u8 *)0xc00011)
#define REQUEST (*(volatile u16 *)0xa11100)
#define RESET   (*(volatile u16 *)0xa11200)
#define ZRAM    ((volatile u8 *)0xa00000)
#define MAIL    0xde

static const u8 *next;
static u8 page;
u16 music_due;
u8 hand_key, hand_age;
extern void hand_perform(u16 pad);

/* Paired byte writes are mandatory. MOVE.W to Z80 RAM loses data. Offset
   the start in an unrolled loop, copying a short prefix before full groups. */
static inline void send(volatile u8 **dst, const u8 **src, u16 pairs)
{
    u16 offset;
    __asm__ volatile (
        "move.w %2,%3\n\t"
        "andi.w #7,%3\n\t"
        "lsl.w #2,%3\n\t"
        "neg.w %3\n\t"
        "lsr.w #3,%2\n\t"
        "jmp 2f(%%pc,%3.w)\n\t"
        "1: .rept 16\n\t"
        "move.b (%1)+,(%0)+\n\t"
        ".endr\n"
        "2: dbra %2,1b"
        : "+a"(*dst), "+a"(*src), "+d"(pairs), "=&d"(offset) : : "cc", "memory");
}

void music_init(void)
{
    PSG = 0x9f;
    PSG = 0xbf;
    PSG = 0xdf;
    PSG = 0xff;
    REQUEST = 0x100;
    RESET = 0x100;
    while (REQUEST & 0x100) {}
    volatile u8 *z = ZRAM;
    const u8 *src = tide;
    send(&z, &src, sizeof(tide) / 2);
    z = ZRAM + 0x600;
    src = percussion;
    send(&z, &src, sizeof(percussion) / 2);
    RESET = 0;
    music_due = 0xffff;
    page = 2;
    hand_key = 0;
    next = score_bytes;
    for (u16 i = 0; i < 128; ++i) __asm__ volatile ("nop");
    REQUEST = 0;
    RESET = 0x100;
}

/* Each header has the PSG byte count in the low nibble and the FM pair
   count in the high nibble. A count of 15 escapes to a full-byte count. */
static inline u16 count(const u8 **p, u16 *tones)
{
    u16 b = *(*p)++;
    *tones = b & 15;
    b >>= 4;
    return b == 15 ? *(*p)++ : b;
}

static inline volatile u8 *open_packet(void)
{
    REQUEST = 0x100;
    while (REQUEST & 0x100) {}
    return ZRAM + (page << 8);
}

static inline void publish(volatile u8 *z)
{
    *z = 0xff;
    ZRAM[MAIL] = page;
    REQUEST = 0;
    page ^= 6;
}

static inline const u8 *send_psg(const u8 *p, u16 n)
{
    if (n) {
        --n;
        __asm__ volatile ("1: move.b (%0)+,(%2)\n\tdbra %1,1b"
                         : "+a"(p), "+d"(n) : "a"(&PSG) : "cc", "memory");
    }
    return p;
}

static inline const u8 *play(const u8 *p)
{
    u16 tones;
    u16 fm = count(&p, &tones);
    if (fm) {
        volatile u8 *z = open_packet();
        send(&z, &p, fm);
        publish(z);
    }
    return send_psg(p, tones);
}

/* The second PSG oscillator is ordinarily an echo. Let the score keep
   running under the live line. Every packet starts with an absolute latch,
   so ownership may switch back on any tick, even during a pitch bend. */
static inline void listen(void)
{
    u16 pad = lead_input;
    if ((pad & 32) | hand_key) hand_perform(pad);
}

static __attribute__((noinline)) void jump(u16 tick)
{
    if (music_due < 12288 && tick == music_due+1) {
        /* A PAL frame spanning two ticks gets both, in score order. */
        const u8 *p = next;
        u16 a, b;
        u16 fm1 = count(&p, &a);
        const u8 *q = p + fm1*2 + a;
        u16 fm2 = count(&q, &b);
        if (fm1 | fm2) {
            volatile u8 *z = open_packet();
            send(&z, &p, fm1);
            send(&z, &q, fm2);
            publish(z);
        }
        send_psg(p, a);
        next = send_psg(q, b);
    } else {
        /* A controller jump or restart lands on a four-bar boundary. */
        hand_key = 0;
        u16 slot = ((tick >> 7) * 171) >> 9; /* floor(tick / 384) */
        play(keyframes + key_index[slot]);
        next = score_bytes + after_key[slot];
    }
    music_due = tick+1;
    listen();
}

void music_tick(u16 tick)
{
    if (tick != music_due) {
        jump(tick);
        return;
    }
    music_due = tick+1;
    next = play(next);
    listen();
}
