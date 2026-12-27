/* The rising Shepard gliss. A pair of independently addressable glass
   faces, three DAC inks per line, and a moving sheet of caustic light. */
#include "fx.h"

extern const u8 gates_start[],gates_end[];
extern void gates_reset(void);
extern u16 hint_vector[24];
extern const struct {
    u16 bytes,pad,pal[16];
    u16 a[4096],b[4096],tour[1664][3],width[64][256][2];
    u8 rail[4096],mask[8192];
    u16 ping_pal[16];
    u8 sparks[10][512];
    u16 ion_pal[32];
    u8 ions[20*32],skin[];
} gem;

typedef struct {
    void *view,*scroll;
    const void *tour,*sizes,*curve;
    u16 theta,spin;
    s16 phase_offset,center_gap;
} Turn;

typedef struct {
    s16 phase,depth,belt,cx,spread,side,offset;
} Slice;
typedef struct {
    Turn turn;
    Sprite s[80];
    u16 page,stopped,view[2][256][5];
    s16 scroll[224][2];
    Slice curve[768];
    s16 path[56][3];
} Tube;
/* Temple keeps the front 16 KiB while these tables are being built. */
_Static_assert(16384+sizeof(Tube)<=sizeof work,"glass scratch");
#define C (*(Tube *)(work+16384))
#define RAIL 864
#define PING 1984
#define ION (PING+16)
#define MASK 1200
#define LAMPS 0xb800
#define SHIFT 0xbc00
/* The double helix opens and closes on the chord changes of bars 2
   and 6. The light solver in tools/caustics.py uses the same two ticks. */
#define OPEN 192
#define CLOSE 576

static void winding(u16 first,u16 end)
{
    for (u16 i=first;i<end;i++) {
        Slice *s=C.curve+i;
        s->phase=(wave(2*i+45)<<5)+(wave(i-29)<<5);
        s->depth=(wave(i)>>7)<<10;
        s->belt=(i&63)<6?256:0;
        s->cx=wave(i+46)>>4;
        s->spread=mul8(wave(2*i),50);
        s->side=cosine(2*i)>0?256:0;
        s->offset=s->depth+(((s->phase+32768)>>6)&1020);
        C.curve[i+256]=C.curve[i+512]=*s;
    }
}

static void assemble(void)
{
    for (u16 i=0;i<8;i++) {
        u16 j=i*10;
        spr(C.s,j,0,i*32,(HI|RAIL)+i*16,SHAPE(4,4));
        for (u16 k=0;k<8;k++)
            spr(C.s,j+k+1,32+k*32,0,(HI|P3|MASK)+k*16,SHAPE(4,4));
        spr(C.s,j+9,288,i*32,(HI|HF|RAIL)+i*16,SHAPE(4,4));
    }
    C.s[79].link&=0xff00;
    C.page=0;
    C.stopped=0;
}

static void start(void)
{
    static const u16 stars[]={0,MD_RGB(1,2,4),MD_RGB(1,1,3),MD_RGB(2,5,7),MD_RGB(5,7,7)};
    reg(5,LAMPS>>9);
    reg(13,SHIFT>>10);
    reg(16,0x11);
    reg(12,0x89);
    cram(0,gem.pal,32);
    cram(96,stars,sizeof stars);
    cram(32,gem.ping_pal,32);
    memcpy(hint_vector,gates_start,gates_end-gates_start);
    set_scan_start(gates_reset);
    reg(0,0x14);
}

void current_init(void)
{
    vram(32,gem.skin,gem.bytes);
    vram(PLANE_A,gem.a,8192);
    vram(PLANE_B,gem.b,8192);
    vram(RAIL*32,gem.rail,4096);
    vram(MASK*32,gem.mask,8192);
    winding(0,256);
    assemble();
    start();
}

#if LINK_CURRENT
/* The expanding hole has overtaken all four corners. Keep the Temple
   stars live in the space between the skin and the empty map. */
void current_rise(Sprite *s,u16 n,u16 stage,u16 t)
{
    if (!stage) {
        static const u16 flat[2]={0};
        set_scan_start(0);
        reg(0,4); reg(10,255); reg(12,0x81);
        reg(2,0x20); reg(4,4); reg(16,0);
        reg(5,LAMPS>>9); reg(13,SHIFT>>10);
        vsram(0,flat,4);
        vram_clear(0x8000,2048);
        cram(0,gem.pal,32);
        lights_load(1008);
    } else if (stage<=7) {
        u16 offset=(stage-1)<<12;
        if (offset<gem.bytes) vram(32+offset,gem.skin+offset,lo(4096,gem.bytes-offset));
    } else if(stage==8) vram(RAIL*32,gem.rail,4096);
    else if(stage<=10) {
        u16 off=(stage-9)<<12;
        vram(MASK*32+off,gem.mask+off,4096);
    } else if (stage<=12) {
        u16 off=(stage-11)<<12;
        vram(PLANE_A+off,gem.a+(off>>1),4096);
    } else if (stage<=14) {
        u16 off=(stage-13)<<12;
        vram(PLANE_B+off,gem.b+(off>>1),4096);
    }
    if(stage<16) winding(stage*16,(stage+1)*16);
    else if (stage==16) assemble();
    if (t>=744) {
        /* Slide the guides on in a staggered pair of waves. */
        cram(26,gem.tour[t-744],6);
        for (u16 i=0;i<7;i++) {
            s16 k=limit(t-744-2*mag(3-i),0,16);
            s16 d=16+(cosine(k*8)>>4);
            spr(s,n++,-d,i*32,(HI|RAIL)+i*16,SHAPE(4,4));
            spr(s,n++,288+d,i*32,(HI|HF|RAIL)+i*16,SHAPE(4,4));
        }
    }
    if (!n) { s[0].y=0; s[0].link=0; n=1; }
    s[n-1].link&=0xff00;
    vram(LAMPS,s,n*8);
    /* A table move must also prime Y, size and links at the old base. */
    if (!stage) vram(SAT,s,n*8);
}

void current_join(void)
{
    reg(2,0x30); reg(4,7);
    start();
}
#endif

static void cast(u16 t)
{
    for (u16 i=0;i<8;i++) {
        Sprite *s=C.s+i*10;
        u16 y=128+i*32-(t&31);
        u16 bank=((i<<5)^t)&32;
        u16 tile=(HI|P3|MASK)+(bank<<2);
        for (u16 k=1;k<=8;k++) {
            s[k].y=y;
            s[k].tile=tile;
            tile+=16;
        }
    }
    vram(LAMPS,C.s,sizeof C.s);
}

#if LINK_REACTOR
extern void reactor_trace(s16 (*p)[3]);

/* Gather the last 224-line ridge into the central discharge. The
   horizontal scroll words are the actual positions of the glass seam. */
static u16 condense(u16 t)
{
    s16 focus=cosine(4+10*(t-738));
    u16 n=0;
    for (u16 i=0;i<7;i++) {
        u16 d=lo(32,(t-738)*(t-737)+2*mag(3-i));
        if (d>=32) continue;
        spr(C.s,n++,-d,i*32,(HI|RAIL)+i*16,SHAPE(4,4));
        spr(C.s,n++,288+d,i*32,(HI|HF|RAIL)+i*16,SHAPE(4,4));
    }
    if (t==738) {
        /* During this one draw the last per-line palette is still live.
           Copy the seam directly so a MULS cannot delay its third ink. */
        for (u16 i=0;i<56;i++) {
            u16 row=4*i+2;
            spr(C.s,n++,252+C.scroll[row][0],row-4,
                HI|P1|(ION+((i+t)&3)),0);
        }
        return n;
    }
    for (u16 i=0;i<56;i++) {
        u16 row=4*i+2;
        s16 y=mul8(row-112,focus);
        s16 x=mul8(C.scroll[row][0]+96,focus);
        x+=mul8(wave(13*i+9*t),mul8(wave(focus>>1),12));
        u16 tile=HI|P1|(ION+((i+t)&3));
        spr(C.s,n++,156+x,108+y,tile,0);
    }
    return n;
}

/* The struck core throws the same fifty-six points onto the first
   projected trefoil. Only its centre is covered by the chime sprite. */
static u16 discharge(u16 n,u16 t)
{
    u16 rest=767-t;
    u16 angle=((rest+1)*(rest+1))>>2;
    s16 radius=256-(product(rest*rest,247)>>9);
    s16 u=mul8(cosine(angle),radius),v=mul8(wave(angle),radius);
    u16 step=t<747 ? 4:t<750 ? 2:1;
    for (u16 i=0;i<56;i+=step) {
        s16 *p=C.path[i];
        s16 x=(product(u,p[0])-product(v,p[1]))>>8;
        s16 y=(product(v,p[0])+product(u,p[1]))>>8;
        u16 hue=p[2]>5?P1:p[2]>-16?P2:P3;
        u16 glint=(wave(i*15+t*11)+256)>>7;
        glint=lo(glint+(t>=762),3);
        if (p[2]>0 && t>=753)
            spr(C.s,n++,152+x,104+y,HI|hue|(ION+4+4*glint),SHAPE(2,2));
        else spr(C.s,n++,156+x,108+y,HI|hue|(ION+glint),0);
    }
    return n;
}
#endif

static void chime(u16 t)
{
    u16 moved=!C.stopped;
    if (!C.stopped) {
        static const u16 flat[2]={0};
        set_scan_start(0);
        reg(0,4);
        reg(10,255);
        reg(12,0x81);
        reg(2,0x30);
        reg(4,6);
        reg(5,SAT>>9);
        reg(13,HSCROLL>>10);
        reg(16,0);
        vram_clear(PLANE_A,2048);
        vsram(0,flat,4);
#if LINK_REACTOR
        vram(ION*32,gem.ions,sizeof gem.ions);
        cram(64,gem.ion_pal,64);
#endif
        C.stopped=1;
    }
    u16 n=0;
    if (t>=744) {
#if LINK_REACTOR
        extern void reactor_prime(u16 stage);
        if(C.stopped==1) reactor_trace(C.path);
        reactor_prime(C.stopped++-1);
#endif
        u16 frame=9-lo((t-743)>>1,9);
        u16 tile=HI|P1|PING;
        vram(PING*32,gem.sparks[frame],512);
        spr(C.s,n++,160,112,tile,SHAPE(4,4));
        spr(C.s,n++,128,112,tile|HF,SHAPE(4,4));
        spr(C.s,n++,160,80,tile|VF,SHAPE(4,4));
        spr(C.s,n++,128,80,tile|VF|HF,SHAPE(4,4));
#if LINK_REACTOR
        n=discharge(n,t);
    } else {
        n=condense(t);
#else
    } else {
        C.s[n++].y=0;
        C.s[0].link=0;
#endif
    }
    C.s[n-1].link&=0xff00;
    vram(SAT,C.s,n*8);
    if (moved) vram(LAMPS,C.s,n*8);
}

u32 current_cue(u16 t)
{
    if (t>=738) {
        chime(t);
        return 0;
    }
    u16 (*p)[5]=C.view[C.page];
    C.page^=1;
    u16 r=48;
    u16 theta,spin,phase=0;
    s16 gap=0;
    u16 power=pulse(t)>>4;
    u16 turn=t+((product(t,t))>>10);
    if (t<OPEN) {
        u16 distance=OPEN-t;
        u16 taper=lo(distance,96);
        r=25+(taper>>2);
        spin=mul8(taper,980+wave(t));
        theta=32768-product(distance,taper<<3);
        if (t<88) r=div_u(product(r,t),88);
    } else if (t<CLOSE) {
        u16 distance=lo(t-OPEN,CLOSE-t);
        r=25;
        spin=0;
        theta=32768;
        phase=lo(distance,64);
        gap=-(phase*5>>3);
    } else {
        u16 distance=t-CLOSE;
        r=25+lo(distance>>2,25);
        spin=distance*6;
        theta=32768+product(distance,distance)*17;
        if (t>685) r=lo(r,738-lo(t,738));
    }
    r=hi(r+(power>>2),2);
    u16 ink=t<88?3*t:turn+169;
    if (solo_level && t<714) {
        s16 force=lo(solo_level,714-t);
        s16 bend=playing_bend(force);
        /* Turn the ridge, then shear the two independently projected
           faces apart on the octave climb. The two sides of the metal
           guide still sample precisely the same CRAM word. */
        s16 twist=force*2+bend;
        if (phase) {
            phase+=twist;
            gap+=bend;
        } else {
            theta+=twist<<9;
            spin+=force*8+bend*24;
        }
        ink=lo(1439,ink+twist*2);
        turn+=twist;
    }
    cast(turn*2);
    C.turn.view=p;
    C.turn.scroll=C.scroll;
    C.turn.tour=gem.tour[ink];
    C.turn.sizes=gem.width[r];
    C.turn.curve=C.curve+(u8)turn;
    C.turn.theta=theta;
    C.turn.spin=spin;
    C.turn.phase_offset=phase*sizeof(Slice);
    C.turn.center_gap=gap;
    vram(SHIFT,C.scroll,sizeof C.scroll);
    raster(p);
    return (u32)&C.turn;
}
