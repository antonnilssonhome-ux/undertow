/* UNDERTOW, bars 72 to 79. A cylindrical camera flies over an elevation
   field. At any yaw a ray's map offsets fit in the index of a MOVE.W.
   Height, surface and distance address one projection and fog table. */
#include "md.h"
#include "trench_table.h"

typedef struct {
    const s16 *ray;
    const u16 *map;
    const u32 *lens;
    u16 *left,*right;
    const s16 *lean;
    const u16 *distance;
    s16 bottom, last;
} Camera;
typedef struct {
    u16 y, shape, pattern, x;
} Sprite;
typedef struct {
    s16 lines[2][28];
    Sprite sat[48];
} Picture;
typedef struct {
    u16 pixels[2][40*72];
    Picture picture[2];
} Frame;
typedef struct {
    Frame render[2];
    Camera camera;
    u16 heading, prepared, page;
    s16 previous;
    u16 tint;
#ifdef TRENCH_CHECK
    u16 stick;
#endif
} Soundings;

#define SEA (*(Soundings *)work)
_Static_assert(sizeof(Camera)==32, "camera layout disagrees with scan.s");
_Static_assert(sizeof(Soundings)<=sizeof(work), "oversize terrain buffers");
#ifdef TRENCH_CHECK
const Frame *volatile trench_check_output;
volatile u16 trench_check_time;
volatile u16 trench_check_stick;
#endif
extern void trench_march(const Camera *camera);
extern void trench_pan(Picture *picture, const s16 *swell, s16 pan, s16 shift,
                       u16 t, s16 yaw, u16 glint);

static inline s16 scale(s16 x,s16 y) { return ((s32)x*y)>>8; }
static inline s16 ocean_wave(u16 p)
{
    if (p>=1536) p-=1536;
    return trench_sin[p];
}

static inline u16 crest(u16 j)
{
    /* Two four-note climbs reach the crest at ticks 258 and 642. */
    return j>=192 && j<=324 ? 256-cosine(2*(j-194)) : 0;
}

static inline u16 light_at(u16 t)
{
    if(t<384) return crest(t)>>6;
    if(t<576) return 9;
    return t<640 ? 9+((t-576)>>3) : 17;
}

typedef struct { s16 level,bend; } Rudder;

static Rudder pilot(u16 t)
{
    /* Ease into the controls after the first chord. Bring the camera
       home before it has to line up with the arch in the next shot. */
    s16 level=solo_level;
    if(!level || (u16)(t-5)>=699) return (Rudder){0,0};
    s16 bend=solo_bend;
    s16 edge=t<354?t-4:704-t;
    if(level>edge) level=edge;
    if(bend>level) bend=level;
    if(bend<-level) bend=-level;
    return (Rudder){level,bend};
}

static u16 flight(Camera *v, u16 t)
{
    /* The camera banks around the caldera. The final arc straightens out
       on the axis of the sanctuary, then dives between its gateposts. */
    u16 angle=2*t;
    if (t>480) {
        u16 j=t>672?192:t-480;
        angle=960+2*j-((u32)(j*j)*342>>16);
    }
    s16 radius=(52<<8)+6*ocean_wave(3*t);
    s16 heading=angle+384+120+((3*t)>>3)+(ocean_wave(3*t)>>3);
    s16 eye=34+(ocean_wave(3*t+384)>>6);
    s16 roll=ocean_wave(3*t)>>6;
    s16 horizon=28+(ocean_wave(2*t)>>6);
    s16 lift=crest(t>=384?t-384:t);
    if (t>=512) {
        u16 j=t-512;
        radius=(52<<8)-(((u32)j*j*38)>>8);
        heading=angle+696+(j>=144 ? 72 : j>>1);
        eye=38+(j>>4)+(lift>>6);
        horizon-=lift>>8;
        roll=scale(roll,256-j);
    } else {
        eye+=lift>>5;
        horizon-=lift>>7;
    }
#ifdef TRENCH_CHECK
    SEA.stick=solo_level*256+(u8)solo_bend;
#endif
    Rudder hand=pilot(t);
    if(hand.level) {
        /* Push inward by two to four cells. One turn is 1536 units.
           The lens covers 30..63 quarter-heights here. Keep the two
           ends of a banked horizon inside the proved sky bounds. */
        s16 turn=hand.level+2*hand.bend;
        radius-=(hand.level*3+hand.bend)*8;
        heading+=turn;
        eye+=turn>>2;
        if(eye<30) eye=30;
        if(eye>63) eye=63;
        roll+=hand.bend>>3;
        s16 limit=horizon<28?horizon-20:36-horizon;
        if(roll>limit) roll=limit;
        if(roll<-limit) roll=-limit;
    }
    if (heading>=1536) heading-=1536;
    u16 x=(128<<8)+scale(radius,ocean_wave(angle+384));
    u16 y=(128<<8)+scale(radius,ocean_wave(angle));
    u16 phase=((x>>7)&1)|((y>>6)&2);
    u16 row=phase*(SECTORS+80)+(heading>>2);
    v->map=trench_reef+(y&0xff00)+(x>>8);
    v->ray=trench_rays+row*DEPTHS;
    v->distance=trench_city+(1+(heading>>2))*FOG_ROWS;
    v->lean=trench_lean+(8+roll)*40;
    v->lens=trench_lens+((eye&3)*EYE_ROWS+EYE_BIAS-(eye>>2))*(MATERIALS*DEPTHS);
    v->bottom=2*(72-horizon);
    return heading;
}

static void decorate(Sprite *sat)
{
    for (u16 i=0;i<48;i++) {
        u16 j=i-24;
        if (i<16) sat[i].shape=0;
        else if (i==16) sat[i].shape=0x0e00;
        else if (i<20) sat[i].shape=0x0400;
        else if (i<24) {
            sat[i].shape=i&1?0x0d00:0x0f00;
            sat[i].pattern=0xe000+CORAL+(i&1?16:0)+(i&2?0x800:0);
        } else if (i<42) {
            sat[i].shape=0x0f00;
            sat[i].pattern=0x4000+TEMPLE+(j%3)*16+(j%6>=3?0x800:0);
        } else {
            sat[i].shape=0x0700;
            sat[i].pattern=0x4000+SPIRE+(i&1?8:0);
        }
        if (i<47) sat[i].shape|=i+1;
    }
}

/* A column is one, two or three hardware sprites from top to bottom.
   The far parapet wraps at 512 pixels. Cull it in Y when off screen to
   keep invisible pieces out of the VDP's per-line fetch budget. */
static inline void column(Sprite *s, s16 x, s16 y, u16 n)
{
    u16 left=(x+128)&511;
    u16 top=(u16)(left-97)<351 ? y+128 : 0;
    s[0].x=left;
    s[0].y=top;
    if(n>=2) {
        s[1].x=left;
        s[1].y=top+32;
    }
    if(n>=3) {
        s[2].x=left;
        s[2].y=top+64;
    }
}

static inline void arch(Sprite *s,s16 x,s16 y)
{
    column(s,x,y,3);
    column(s+3,x+32,y,3);
}

static void school(Sprite *s,u16 t,s16 yaw)
{
    s16 j=t&255;
    s16 left=324-2*j+(j>>2);
    u16 flip=0;
    if(t>=256 && t<512) {
        left=288-left;
        flip=0x800;
    }
    s16 high=74+(wave(2*t)>>4)+(wave(t+89)>>4);
    column(s+16,left,high,1);
    s[16].pattern=0xe000+MANTA+12*((t>>3)&3)+flip;
    for (u16 i=1;i<4;i++) {
        s16 trail=14+29*i;
        s16 y=high+(i&1?-8:22)+(wave(t*3+i*53)>>5);
        column(s+16+i,left+(flip?-trail:trail),y,1);
        s[16+i].pattern=0xe000+CALF+2*(((t>>2)+i)&3)+flip;
    }
    /* Reveal only the upper 27 rows of the 48-pixel fans. The trunks
       stay cropped even at the crest and both wraps happen offscreen. */
    s16 dx=(t*3)&255;
    column(s+20,186+(dx>>1),224-((27*wave(dx))>>8),2);
    dx=(t*2+129)&255;
    column(s+22,86-(dx>>1),224-((26*wave(dx))>>8),2);
    s16 dy=62+(ocean_wave(2*t)>>5);
    arch(s+24,10-yaw,dy-12);
    arch(s+30,78-yaw,dy+5);
    arch(s+36,296-yaw,dy-1);
    column(s+42,176-yaw,dy+24,2);
    column(s+44,217-yaw,dy+7,2);
    column(s+46,422-yaw,dy+29,2);
}

static void breathe(Picture *picture, u16 t, s16 yaw, s16 shift)
{
    s16 pan=-16+(wave(t>>1)>>5);
    u16 light=pulse(t);
    trench_pan(picture,trench_swell+(t&255),pan,shift,t,yaw,(light&15)>>2);
    school(picture->sat,t,yaw);
}

static void show(const Picture *picture, u16 t)
{
    vram(SAT,picture->sat,sizeof picture->sat);
    vram_step(HSCROLL,picture->lines[0],56,32);
    vram_step(HSCROLL+2,picture->lines[1],56,32);
    u16 tint=light_at(t);
    Rudder hand=pilot(t);
    u16 p=trench_keyrow[hand.level];
    if(p) {
        /* At full strength the three underwater colour schemes converge
           on one palette. Reuse those three slots for the bass lights. */
        s16 h=trench_pitch[hand.bend+32];
        u16 theme=tint<9?0:tint<14?1:2;
        if(p==12) {
            u16 beat=pulse(t);
            theme=beat>=160?2:beat>=80;
        }
        u16 index=15*theme+p+h-4;
        cram(0,trench_keys+index*64,128);
        SEA.tint=65535;
        return;
    }
    cram(0,trench_pal+32*((tint<<3)+(pulse(t)>>5)),64);
    if(tint!=SEA.tint) {
        cram(64,trench_sea+32*tint,64);
        SEA.tint=tint;
    }
}

static void prepare(Frame *buffer, u16 t)
{
    u16 yaw=flight(&SEA.camera,t);
    s16 delta=(s16)yaw-SEA.previous;
    if(delta<-768)delta+=1536;
    if(delta>768)delta-=1536;
    s16 between=-2-(SEA.previous&3)-(delta>>1);
    if(between>-1)between=-1;
    if(between<-63)between=-63;
    SEA.heading=yaw;
    SEA.prepared=t;
    breathe(buffer->picture,t?t-1:0,t?yaw-(delta>>1):yaw,t?between:-2-(yaw&3));
}

static void reset_reef(void)
{
    SEA.page=1;
    SEA.previous=0;
    SEA.tint=0;
    for (u16 i=0;i<2;i++) {
        decorate(SEA.render[i].picture[0].sat);
        decorate(SEA.render[i].picture[1].sat);
    }
    prepare(SEA.render,0);
}

static void surface(void)
{
    static const u16 offset[2]={0,1};
    reg(11,2);
    reg(7,22);
    vsram(0,offset,4);
    cram(64,trench_sea,64);
}

void trench_init(void)
{
    period=2;
    reset_reef();
    surface();
    /* March overwrites the first two words of each four-word group.
       Clear just the interleaved transparent halves on both pages. */
    vram_clear_step(36,11520,8);
    vram_clear_step(38,11520,8);
    cram(0,trench_pal,64);
    vram(PLANE_A,trench_page0,sizeof trench_page0);
    vram(PLANE_B,trench_page1,sizeof trench_page1);
    vram(1441*32,trench_patterns,95*32);
#if TRENCH_TILES>95
    vram(0xd000,trench_patterns+95*32,32*(TRENCH_TILES>223?128:TRENCH_TILES-95));
#endif
#if TRENCH_TILES>223
    vram(0xf800,trench_patterns+223*32,32*(TRENCH_TILES-223));
#endif
}

#if LINK_TRENCH
_Static_assert(sizeof(Soundings)<=28672,"shared sonar workspace");
_Static_assert(TRENCH_TILES>223 && TRENCH_TILES<=287,"review terrain staging");

/* The oscilloscope occupies one 4 KiB hole in the back page. Every
   other pattern can already take its final position. March the approach
   in eight slices of five columns each, one slice per display field. */
void trench_prime(u16 stage)
{
    if (stage>=1 && stage<=4) {
        u16 j=stage-1;
        decorate(SEA.render[j>>1].picture[j&1].sat);
    }
    switch(stage) {
    case 1:
        SEA.page=1;
        SEA.previous=SEA.tint=0;
        SEA.prepared=0;
        SEA.heading=flight(&SEA.camera,0);
        vram(PLANE_A,trench_page0,sizeof trench_page0);
        break;
    case 2: vram(PLANE_B,trench_page1,sizeof trench_page1); break;
    case 3: vram(1441*32,trench_patterns,95*32); break;
    case 4: vram(0xd000,trench_patterns+95*32,4096); break;
    case 5: vram(0xf800,trench_patterns+223*32,32*(TRENCH_TILES-223)); break;
    case 6: case 7: case 8: case 9: case 10: case 11: {
        u16 lane=stage<9?4:6;
        u16 i=stage-(stage<9?6:9);
        vram_clear_step(32+lane+(i<<14),i==2?2040:4096,8);
        if(i==2) vram_clear_step(0xb000+lane,264,8);
        break;
    }
    default:
        if (stage>=12 && stage<20) {
            u16 column=(stage-12)*5;
            u16 addr=32+column*576;
            Camera *v=&SEA.camera;
            v->left=SEA.render[0].pixels[0]+column*72;
            v->right=SEA.render[0].pixels[1]+column*72;
            v->last=4;
            trench_march(v);
            vram_step(addr,v->left,720,8);
            vram_step(addr+2,v->right,720,8);
            v->ray+=10*DEPTHS;
            v->distance+=10*FOG_ROWS;
            v->lean+=5;
        }
    }
}

void trench_join(void)
{
    reg(16,1);
    surface();
    vram_clear_step(0xa004,1024,8);
    vram_clear_step(0xa006,1024,8);
}
#endif

#if LINK_TEMPLE
#include "portico.h"
#endif

void trench_draw(u16 t)
{
#if LINK_TEMPLE
    if(t>=717 && period==1) {
        enter(t);
        return;
    }
#endif
    /* Each tile column holds two 72-word vertical runs. The first upload
       and the second drawing pass can overlap, so the two halves use
       disjoint data in the same display buffer. */
    enum { FIRST=20, SECOND=40-FIRST };
    Camera *v=&SEA.camera;
    u16 page=SEA.page^1;
    Frame *buffer=SEA.render+page;
    if (t!=SEA.prepared) prepare(buffer,t);
#ifdef TRENCH_CHECK
    u16 stick=SEA.stick;
#endif
    u16 yaw=SEA.heading;
    u16 addr=32+page*23040;
    s16 shift=-2-(yaw&3);
    SEA.previous=yaw;
#if LINK_TRENCH
    if (!t && period==1) {
        period=2;
        goto already_drawn;
    }
#endif
    v->left=buffer->pixels[0];
    v->right=buffer->pixels[1];
    /* The opening chord is expensive. The first pair of tick 2 was
       rendered during setup. On PAL a skip can call for tick 3 instead,
       in which case every column is needed. */
    u16 seed=t==2;
    if(seed) {
        v->left+=72;
        v->right+=72;
        v->ray+=2*DEPTHS;
        v->distance+=2*FOG_ROWS;
        v->lean++;
    }
    v->last=FIRST-1-seed;
    trench_march(v);
    vram_step(addr,buffer->pixels[0],FIRST*144,8);
    vram_step(addr+2,buffer->pixels[1],FIRST*144,8);
    show(buffer->picture,t?t-1:0);
    slice_async();
    v->ray+=2*(FIRST-seed)*DEPTHS;
    v->distance+=2*(FIRST-seed)*FOG_ROWS;
    v->lean+=FIRST-seed;
    v->left=buffer->pixels[0]+FIRST*72;
    v->right=buffer->pixels[1]+FIRST*72;
    v->last=SECOND-1;
    trench_march(v);
    vram_step(addr+FIRST*576,v->left,SECOND*144,8);
    vram_step(addr+FIRST*576+2,v->right,SECOND*144,8);
#if LINK_TRENCH
already_drawn:
#endif
    breathe(buffer->picture+1,t,yaw,shift);
    show(buffer->picture+1,t);
    reg(2,page?0x38:0x30);
    reg(4,page?7:6);
    SEA.page=page;
#if LINK_TEMPLE
    /* Finish on the first terrain bank, with both planes on C000.
       Lift the camera into a full-rate run through the stone portal. */
    if(t>=717 && !page) {
        G.age=0;
        G.yaw=yaw;
        period=1;
    }
#endif
    /* Spend the second tick's slack on the next interpolated picture.
       On PAL, an extra song tick occasionally invalidates the prediction
       and the next draw simply recomputes it. */
    prepare(SEA.render+(page^1),t+2);
    if(!t) {
        v->left=SEA.render[1].pixels[0];
        v->right=SEA.render[1].pixels[1];
        v->last=0;
        trench_march(v);
    }
#ifdef TRENCH_CHECK
    trench_check_output=buffer;
    trench_check_stick=stick;
    trench_check_time=t;
#endif
}
