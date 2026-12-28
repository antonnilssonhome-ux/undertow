/* A score clock in the vertical interrupt drives a foreground producer.
   The IRQ only sees completed packets. A slow picture can never suspend
   the music or expose the next frame's partly built DMA list. */
#include "md.h"

typedef struct {
    void (*init)(void);
    void (*draw)(u16 t);
    void (*join)(void);
    u16 first, duration, lead;
} Part;
#include "program.h"

/* boot.s fills in the numbers with MOVEP. It relies on this order and on
   the first three fields of the list. */
typedef struct { u16 step, lenhi, lenlo, srchi, srcmid, srclo, cmdhi, cmdlo; } Transfer;
typedef struct {
    u16 count, bytes;
    Transfer *next;
    u16 nregs, regs[16];
    const void *scan;
    Transfer dma[48];
} Batch;

u8 work[51200] __attribute__((section(".arena"),aligned(4)));
volatile u32 vtimer;
volatile u16 buttons;
volatile u16 lead_input, riff_on;
u16 riff_head, riff_length;
volatile u16 solo_level;
volatile s16 solo_bend;
const void * volatile scan_data;
static void (*volatile scan_start)(void);
u16 period, is_pal, scene_start, scene_length;
volatile u16 scene, song, shown, presents, missed, last_bytes, last_line, errors;
static volatile u16 staging;
volatile u16 end_line, on_screen;
volatile u16 submit_line, submit_ticks;
volatile u16 primed_line, primed_tick;
volatile u16 entry_time;
static volatile u16 last_post, last_post_line;
volatile u16 command;
static volatile u16 seek, seek_to, playing, pal_sub;
static Batch lists[2];
static Batch *const sides[2] = {lists,lists+1};
static u16 writing, setup, enable_hint, final_t;
volatile u16 pending;
static volatile u16 deadline, reveal, finish;
u16 prime;
static u16 first_ink[64];
static const u16 closed[2] = {48,0};
const void *outgoing;
extern u16 hint_vector[24];
extern void null_irq(void);
extern void send_dma(const Transfer *packets, u16 count);
static const u16 zeros[2048] = {0};

static inline void barrier(void) { __asm__ volatile ("" ::: "memory"); }
static inline void wait_batch(void) { while (pending) { } barrier(); }

static void push(u16 mode, u16 dst, const void *from, u16 bytes, u16 step)
{
    Batch *q = sides[writing];
    u32 addr = (u32) from;
    if ((addr | bytes) & 1) { errors |= 1; return; }
    while (bytes) {
        u32 limit = 0x20000 - (addr & 0x1ffff);
        u16 len = bytes > limit ? (u16)limit : bytes;
        if (q->count == 48) { errors |= 2; return; }
        Transfer *p = q->dma + q->count;
        u16 words = len >> 1;
        p->step = 0x8f00 | step;
        p->lenlo = 0x9300 | (u8)words;
        p->lenhi = 0x9400 | (words >> 8);
        p->srclo = 0x9500 | (u8)(addr >> 1);
        p->srcmid = 0x9600 | (u8)(addr >> 9);
        p->srchi = 0x9700 | ((addr >> 17) & 127);
        p->cmdhi = ((mode == 1) ? 0xc000 : 0x4000) | (dst & 0x3fff);
        p->cmdlo = ((mode == 2) ? 0x90 : 0x80) | (dst >> 14);
        if (setup) send_dma(p, 1);
        else { q->count++; q->bytes += len; q->next = p+1; }
        bytes -= len;
        if (bytes) { dst += words*step; addr += len; }
    }
}
void vram_any(u16 dst, const void *src, u16 n) { push(0,dst,src,n,2); }
void vram_step_any(u16 dst, const void *src, u16 n, u16 step) { push(0,dst,src,n,step); }
void vram_clear_step(u16 dst, u16 n, u16 step)
{
    while (n) {
        u16 chunk = n > sizeof zeros ? sizeof zeros : n;
        push(0,dst,zeros,chunk,step);
        dst += (chunk>>1)*step;
        n -= chunk;
    }
}
void vram_clear(u16 dst, u16 n) { vram_clear_step(dst,n,2); }
void cram_any(u16 dst, const void *src, u16 n)
{
    /* A palette write can leak a dot even while the screen is off.
       Merge all setup and first-pose changes in RAM. Publish the
       finished palette once in the same VBlank as the reveal. */
    if (prime) {
        if (dst>128 || n>128-dst || ((dst|n)&1)) { errors|=8; return; }
        memcpy(first_ink+(dst>>1),src,n);
    } else push(1,dst,src,n,2);
}
void vsram_any(u16 dst, const void *src, u16 n) { push(2,dst,src,n,2); }
void reg(u16 index, u16 value)
{
    u16 cmd = 0x8000 | (index << 8) | (u8)value;
    if (setup) {
        if (!index && (value & 0x10)) { enable_hint = cmd; cmd &= ~0x10; }
        CTRL16 = cmd;
    } else {
        Batch *q = sides[writing];
        if (q->nregs == 16) { errors |= 4; return; }
        q->regs[q->nregs++] = cmd;
    }
}

void set_hint(void (*handler)(void))
{
    *(volatile u16 *)hint_vector = 0x4ef9;
    *(volatile u32 *)(hint_vector+1) = (u32)(handler ? handler : null_irq);
}
void raster(const void *table) { sides[writing]->scan = table; }
void set_scan_start(void (*handler)(void)) { scan_start = handler; }

static void post(u16 due, u16 final)
{
    wait_batch();
    deadline = due;
    finish = final;
    last_post = vtimer;
    last_post_line = VLINE;
    barrier();
    pending = writing+1;
    writing ^= 1;
    Batch *q = sides[writing];
    q->count = q->nregs = q->bytes = 0;
    q->next = q->dma;
    q->scan = 0;
    outgoing = setup ? (const void *)closed : q;
}
void slice_async(void) { post((u16)vtimer+1, 0); }
void slice(void) { slice_async(); wait_batch(); }

/* The same resolved fingering drives the effects and the music. */
extern void read_pad(void);

void tick_irq(void)
{
    vtimer++;
    last_bytes = 0;
    if (pending && (s16)((u16)vtimer-deadline) >= 0) {
        Batch *q = sides[pending-1];
        send_dma(q->dma, q->count);
        if (q->scan) scan_data = q->scan;
        for (u16 i = 0; i < q->nregs; i++) CTRL16 = q->regs[i];
        if (finish) {
            if (reveal) {
                if (!on_screen) {
                    if (enable_hint) CTRL16 = enable_hint;
                    CTRL16 = 0x8174;
                }
                reveal = 0;
                on_screen = 1;
                if (seek) {
                    song = seek_to;
                    pal_sub = 0;
                    riff_head = 0;
                    playing = 1;
                    seek = 0;
                }
                entry_time = song;
                scene = staging;
            }
            shown = final_t;
            presents++;
        }
        last_line = VLINE;
        last_bytes = q->bytes;
        submit_line = last_post_line;
        submit_ticks = (u16)vtimer-last_post;
        pending = 0;
    }
    if (scan_start && on_screen && scan_data) scan_start();
    read_pad();
    if (playing) {
        u16 t = song;
        music_tick(t);
        if (is_pal && ++pal_sub == 5) { pal_sub = 0; t++; }
        song = ++t >= 12288 ? t-12288 : t;
    }
    end_line = VLINE;
}

static void clean_screen(void)
{
    /* Two 64 x 32 planes. The window is parked at D000 and never selected.
       On entry the previous scene has relinquished its raster handler. */
    static const u8 vdp[] = {
        0x04,0x34,0x30,0x34,0x07,0x78,0,0,0,0,0xff,3,
        0x81,0x3d,0,2,1,0,0,0,0,0,0,0
    };
    setup = 1;
    outgoing = closed;
    enable_hint = 0;
    set_hint(0);
    scan_data = 0;
    scan_start = 0;
    for (u16 i = 0; i < sizeof(vdp); i++) reg(i, vdp[i]);
    prime=1;
    memset(first_ink,0,sizeof first_ink);
    vsram(0,zeros,80);
    /* Each scene supplies its own patterns. Tile zero, both name tables,
       SAT and line tables are the public empty surface at handoff.
       The comparison builds fill the rest with zero or a sentinel. */
#if defined(CLEAR_ALL) || defined(CHECK_RESIDUE)
#ifdef CHECK_RESIDUE
    static const u16 residue[512] = {[0 ... 511] = 0xed73};
    for (u16 i = 0; i < 48; i++)
        vram(i<<10,residue,1024);
#else
    for (u16 i = 0; i < 12; i++)
        vram(i<<12, zeros, 4096);
#endif
#endif
    vram_clear(0,32);
    vram_clear(0xc000,16384);
    period = 1;
}

/* song is the tick that will play on the NEXT vertical interrupt. */
static inline s16 relative_time(void)
{
    s16 t = song-scene_start;
    if (scene_length > 6144) return t;
    if (t < -6144) t += 12288;
    if (t > 6144) t -= 12288;
    return t;
}

void run_show(void)
{
    is_pal = (*(volatile u8 *)0xa10001 & 0x40) != 0;
    riff_length = is_pal ? 160 : 192;
    song = 0;
    for (u16 i = 0; i < 2; i++) {
        Transfer *p = lists[i].dma;
        lists[i].next = p;
        for (u16 k = 0; k < 48; k++, p++) {
            p->lenhi = 0x9400;
            p->lenlo = 0x9300;
            p->srchi = 0x9700;
            p->srcmid = 0x9600;
            p->srclo = 0x9500;
        }
    }
    music_init();
    clean_screen();
    __asm__ volatile ("move.w #0x2300,%%sr" ::: "memory");
    /* A line interrupt can already be pending at reset, even with the
       display off. Drain it on the empty vector before handing a raster
       routine a pointer to its first visible line. R10 is still FF. */
    CTRL16=0x8014;
    __asm__ volatile ("nop\n\tnop\n\tnop\n\tnop\n\tnop\n\tnop" ::: "memory");
    CTRL16=0x8004;
    u16 index = FIRST_PART;
    u16 jump = 1;
    u16 joined = 0;
    for (;;) {
        const Part *part = parts+index;
        staging = index;
        scene_start = part->first;
        scene_length = part->duration;
        if (joined) {
            /* The previous draw prepared the new scene in unused VRAM.
               No display disable, clear, or hidden setup transfer. */
            period = 1;
            part->join();
        } else {
            part->init();
            setup = 0;
            outgoing = sides[writing];
        }
        part->draw(0);
        if (!joined) {
            prime=0;
            cram(0,first_ink,128);
        }
        wait_batch();
        primed_line=VLINE;
        primed_tick=relative_time();
        if (joined && (s16)primed_tick>0) missed++;
        if (!jump) while (relative_time() < 0) { }
        else { seek_to = scene_start; seek = 1; }
        reveal = 1;
        final_t = 0;
        post((u16)vtimer+1, 1);
        wait_batch();
        for (;;) {
            u16 base = (u16)vtimer;
            u16 span = period;
            s16 t = relative_time() + span-1;
            if (t >= (s16)(scene_length-part->lead) || command & 0xdc) break;
            if (t < 0) t = 0;
            part->draw(t);
            wait_batch();
            u16 due = base + span;
            if ((s16)((u16)vtimer-due) >= 0) missed++;
            final_t = t;
            post(due, 1);
            wait_batch();
        }
        /* Consume the accepted edge here. A fresh press during loading
           or on the opening beat of a join belongs to the new part. */
        u16 events = command;
        command = 0;
        u16 next = index+1 == PART_COUNT ? 0 : index+1;
        /* A two-chapter test loops back to a nonadjacent score tick. */
        u16 target = part->first + part->duration;
        if (target == 12288) target=0;
        jump = events != 0 || PART_COUNT == 1 || parts[next].first!=target;
        if (events & 0x80) next = index;
        else if (events & 0x44) next = index ? index-1 : PART_COUNT-1;
        index = next;
        joined = !jump && parts[next].join;
        if (joined) continue;
        reg(0,4);
        reg(1,0x34);
        reg(7,0);
        cram(0,zeros,128);
        slice();
        on_screen = 0;
        clean_screen();
    }
}
