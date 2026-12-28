/* UNDERTOW, pelagic flight. All positions, coverage and vertex transforms
   are calculated for the current song position on the 68000. */
#include "md.h"

typedef struct { s16 x, y, z, hinge; } Vertex;
typedef struct { u16 a, b, c, material; } Face;
typedef struct { s16 x,y; } Point;
typedef struct { s16 lo,hi; } Bounds;
typedef struct { s16 x,y,z; } Vec;
typedef struct { Vec right, down, toward; s16 x,y,distance; } View;
#include "manta.h"
#include "bearing.h"
#include "lamps.h"
#include "surface.h"
#if LINK_DAYBREAK
#include "daybreak_table.h"
#define ray_sun day_cloud
#define ray_tide day_tide
#else
extern const u8 ray_sun[],ray_tide[];
#endif

#define TILE_LIMIT 304
#define LIFT_LIMIT 224
#define LIFT_MAP (127*32)
#define FAR_BANK 1984
#define STRIPS 28
#define MAP_BYTES (STRIPS * 128)
#define LINKS 10
#define LAMPS (10 + LINKS)
#define MOTES 24
#define TRACKS 4
#define ECHO_START (LAMPS+MOTES+TRACKS)
#define GLIDE_END 1062
/* Faces that may wait for the next pose, and the line that decides it. */
#define LAST_FACES 16
#define LAST_LINE 136
#define LIGHT 0xe000
#define DIM   0x6000

typedef struct { u16 y,link,tile,x; } Sprite;
typedef struct { Point side[2][5]; } Edge;

typedef struct {
    u16 map[STRIPS][64];
    u32 pat[TILE_LIMIT*8];
    u16 count,lo,hi,first,rows,reflected,base;
    Sprite lamp[LAMPS];
    Sprite echo[LINKS+1];
    Edge edge;
} Drawing;

typedef struct {
    const u32 *color;
    s16 ax,bx,cx,ab,bc,top,bias;
} Triangle;

typedef struct {
    u16 lines[320];
    u16 v,shaft[40];
    Sprite lamp[LAMPS],motes[MOTES+TRACKS];
} Water;

typedef struct {
    Drawing page[2];
    Point pose[2][GEO_POINT_COUNT+LINKS];
    Point *pts;
    Point tail[LINKS];
    s16 space[3*(GEO_POINT_COUNT+LINKS)+8];
    Vec hinge[9];
    Bounds extent[STRIPS];
    u32 *rows[224];
    Triangle tris[GEO_FACE_COUNT];
    u16 ready,ascend,sky_rows,surfaced;
    u16 landing,tail_phase,arrival,tide;
#if LINK_MAELSTROM
    Sprite hull[32];
    u16 departed;
#endif
    Water water[3];
    Edge visible;
    View view;
    const u32 *shades[32];
    /* Whole pixels towards the next pose, for one and two thirds. */
    u16 gliding,columns,lean_from,lean_size;
    s16 runs[4];
    Triangle *rest,*stop;
    s16 band[14][2],column[2][20];
    u16 lean[2][224];
} Stage;

#define arena (*(Stage *)work)
_Static_assert(sizeof(Stage) <= sizeof(work), "geometry work area");
_Static_assert(sizeof(Triangle)==18, "span.S structure");
extern Triangle *ray_gather(const Point *points, const Face *faces, Triangle *out,
                            Bounds *bounds, const u32 **shades, const s16 *runs);
extern void ray_paint(const Triangle *begin, const Triangle *end, u32 **lines);
extern s16 ray_layout(const Bounds *b,u16 *map,u32 *pat,u32 **rows,u16 base,u16 limit,
                      void *prior_end,s16 prior_rows);
extern void ray_clear(void *end, u16 tiles);
extern void ray_scroll(u16 *to, u16 pan, u16 horizon, u16 tick);
extern void ray_motes(Sprite *dst,u16 tick,u16 cut);
extern void ray_motes_pair(const Sprite *before,Sprite *between,Sprite *dst,u16 tick,u16 cut,u16 gap);
extern void ray_mirror(u16 *map);
extern void ray_charge(Sprite *dst,u16 tick);
extern void ray_ocean(u16 *lines,u16 pan,u16 tick);
extern void ray_glide(const Point *was,const Point *now,s16 (*band)[2],s16 (*column)[20]);
extern void ray_lean(u16 *end0,u16 *end1,const s16 (*end)[2],u16 bands);
extern void ray_lights(const Sprite *was,const Sprite *now,Sprite *near,Sprite *far,
                       const s16 (*band)[2],const s16 *column,u16 links);
extern void ray_lift_plane(u16 *shaft,const s16 *column);
extern void ray_columns(u16 *shaft,const s16 *column,u16 v);
extern void ray_project(const View *view,const Vec *hinges,const Point *offsets,
                        Point *projected,s16 *space,const u16 *scale);
extern const u8 ray_city[];
extern const u8 ray_sprites[];
extern const u32 ray_shade[11][512];
extern const u16 ray_grades[17*4][64];
extern const u16 ray_chord[4*17][16];
extern const u8 ray_lift[];
extern const u16 ray_lit[25*4][64];
extern const u16 ray_air[8][32];
extern const u16 ray_foam[2][64];
extern const u32 ray_surge[80];

#ifdef GEO_STATS
volatile u16 ray_cells, ray_spans, ray_prims, ray_large, ray_start, ray_setup, ray_finish, ray_t;
volatile u16 ray_cam,ray_shape,ray_before,ray_draw;
#define CLOCK ((u16)(vtimer<<8) | VLINE)
#define TRACE(a,b) (a=(b))
#else
#define TRACE(a,b)
#endif

static inline s32 mul(s16 a, s16 b)
{
    s32 p;
    __asm__("muls.w %1,%0" : "=d"(p) : "dm"(b), "0"(a));
    return p;
}
static inline s16 q(s16 a, s16 b) { return (s16)((mul(a,b)+128)>>8); }

/* Exact unsigned division by three through 32767. All time, phase and
   scroll products below fit that range even on the last song tick. */
static inline u16 third(u16 x)
{
    u32 product;
    __asm__("mulu.w #21846,%0" : "=d"(product) : "0"(x));
    return product>>16;
}

/* These are camera marks every two beats. The intervening arc is a cubic
   through four marks. Angles use a 1024-step turn, including the continuous
   sweep past both wingtips in the second phrase. */
typedef struct { s16 yaw, pitch, bank, x, y, depth; } Mark;
static const Mark cruise[] = {
    { 185,  89, -47,  44,  91,850},
    { 139,  90, -44,  72,  95,690},
    {  78,  82, -28, 120, 110,448},
    {   0, 100,   7, 167, 107,312},
    { -42, 108,  23, 181, 108,303},
    { -68,  87,  34, 169, 120,277},
    { -20,  54,   2, 148, 112,235},
    {  29, 100, -29, 141, 103,291},
    {  46, 125, -26, 160, 112,314},
    {  16, 113,  18, 175, 121,277},
    {  93,  91,  64, 190, 113,312},
    { 212, 144, 106, 175,  91,371},
    { 367, 142,  92, 153,  99,366},
    { 504, 114,  18, 144, 106,325},
    { 653, 117, -65, 128,  99,340},
    { 839, 168,-101, 152, 123,386},
    { 985,  89, -43, 175, 114,296},
    {1056,  54,   0, 162, 107,255},
    {1093, 82,  25, 143, 104,274},
    {1128, 118,  76, 158, 111,332},
    {1230, 138,  98, 183, 117,386},
    {1400, 114,  68, 168, 111,362},
    {1508,  72,  11, 150, 102,366},
    {1528,  96,  -7, 160, 108,445},
    {1545, 107, -20, 160, 119,650},
    {1564, 106,-222, 176, 112,842},
    {1594, 109,-415, 182, 111,859}
};
static const Mark climb[] = {
    {454,116,-12,162,210,630},
    {476,119,-16,160,169,478},
    {508,133,  1,160,134,394},
    {555,108, 27,144,117,322},
    {622, 82, 71,137,123,340},
    {740, 92,104,151,108,384},
    {870,106, 92,178, 98,387},
    {971, 89, 39,179,117,331},
    {1019,67,  0,162,131,271},
    {1061,91,-19,153,119,293},
    {1028,94,  6,173, 64,324},
    { 984,67, 17,194, 62,294},
    { 952,72, 26,183, 71,316},
    { 922,96, 38,141, 50,357},
    { 850,92, 82,131, 64,419},
    { 731,62, 65,149, 61,447},
    { 599,69, 33,161, 82,559},
    { 504,91, -4,160, 91,812},
    { 501,89, -4,160, 92,853}
};

/* B nudges the instrument into a turn. Pitch bend steers it through
   the original camera spline. Pull the lens back as the bank steepens
   to keep the near wing, all its lamps and the reflected tips in view. */
static void steer(s16 *v,u16 t,u16 level)
{
    s16 edge=(arena.ascend?684:1056)-t;
    if(t<=12 || edge<=0) return;
    if(edge>t-12) edge=t-12;
    s16 f=(level>>3)+(solo_bend>>1);
    if(f< -12) f=-12;
    if(f>edge) f=edge;
    if(f< -edge) f=-edge;
    v[0]+=2*f;
    v[1]+=f>>1;
    v[2]-=3*f;
    v[3]+=f;
    v[4]-=f;
    /* A low turn already dips the outer wing. Leave clearance for
       the glint between that wing and the surface. */
    if(f<0) v[4]+=(f-2)>>2;
    s16 swing=f<0?-f:f;
    v[5]+=5*swing;
    if(arena.ascend && t<192) {
        /* In the first two bars the tail enters from below. Widen
           the view on a turn so the tip clears the frame on time. */
        if(swing>6) swing=6;
        v[5]+=q(24*swing,t<160?32:192-t);
    } else if(arena.ascend && t>352) {
        /* Ease the bank and vertical travel down before the waterline
           bisects the view. Reflection reuses the upper sixteen rows. */
        s16 w=t<384?t-352:32;
        v[2]+=q(16*w,f);
        v[4]+=q(4*w,f);
    }
}

static void camera(View *v, u16 t)
{
    if(t>=scene_length) t=scene_length-1;
    u16 mark=third(t>>4);
    const s16 *p=(const s16 *)((arena.ascend?climb:cruise)+mark);
    s16 f=third((t-mark*48)*16+1), f2=q(f,f), f3=q(f,f2);
    s16 a=-f+2*f2-f3, b=512-5*f2+3*f3, c=f+4*f2-3*f3, d=f3-f2;
    s16 val[6];
    for(u16 k=0;k<6;k++,p++)
        val[k]=(mul(a,p[0])+mul(b,p[6])+mul(c,p[12])+mul(d,p[18])+256)>>9;
    u16 level=solo_level;
    if(level) steer(val,t,level);
    s16 yaw=val[0],pitch=val[1],roll=val[2];
    s16 sy=turn[yaw&1023], cy=turn[(yaw+256)&1023];
    s16 sp=turn[pitch&1023], cp=turn[(pitch+256)&1023];
    s16 sr=turn[roll&1023], cr=turn[(roll+256)&1023];
    s16 u=q(sy,sp), w=q(cy,sp);
    v->right.x=(q(cy,cr)+q(u,sr))>>1;
    v->right.y=q(cp,sr)>>1;
    v->right.z=(q(sy,cr)-q(w,sr))>>1;
    v->down.x=(q(cy,sr)-q(u,cr))>>1;
    v->down.y=-q(cp,cr)>>1;
    v->down.z=(q(sy,sr)+q(w,cr))>>1;
    v->toward.x=-q(sy,cp)>>1;
    v->toward.y=sp>>1;
    v->toward.z=q(cy,cp)>>1;
    v->x=val[3];
    v->y=val[4];
    v->distance=val[5];
    if(t>1104) {
        /* Follow the throat to the left, then let the lens pull back
           through the last quarter turn. Preserve the depth transform. */
        v->x-=q(wave(third((t-1104)*8)),27);
        if(t>1122) {
            s16 z=256-3*(t-1122);
            v->right.x=q(v->right.x,z);
            v->right.y=q(v->right.y,z);
            v->right.z=q(v->right.z,z);
            v->down.x=q(v->down.x,z);
            v->down.y=q(v->down.y,z);
            v->down.z=q(v->down.z,z);
        }
    }
}

static void transform(u16 t)
{
    /* How far each hinge bends out, up and back. */
    static const struct { u16 lag; s16 x,y,z; } bend[] = {
#define BEND(k) {k>>2,(17*k+128)>>8,(52*k+128)>>8,(10*k+128)>>8}
        BEND(75),BEND(139),BEND(185),BEND(249)
#undef BEND
    };
    View *v=&arena.view;
    camera(v,t);
    Vec *b=arena.hinge;
    b[0].x=b[0].y=b[0].z=0;
    u16 phase=arena.ascend && t<384?t*4:third(t*8);
    for (s16 side=-1;side<=1;side+=2) {
        u16 sweep=phase+side*16;
        for (u16 i=0; i<4; i++) {
            s16 a=sweep-bend[i].lag;
            s16 s=wave(a);
            b++;
            b->x=-2*side*q(bend[i].x,q(s,s));
            b->y=2*q(bend[i].y,s);
            b->z=-2*q(bend[i].z,wave(a+12));
        }
    }
    TRACE(ray_cam,CLOCK);
    for (s16 j=1;j<=LINKS;j++) {
        arena.tail[j-1].x=2*q(j*2,wave(phase-j*19));
        arena.tail[j-1].y=2+2*q(j,wave((phase>>1)+j*15));
    }
    if(arena.ascend && t>714) {
        /* Relax the steering curl as the wings level out. */
        s16 flex=t<762?third((762-t)*16):0;
        for(u16 j=0;j<LINKS;j++) {
            arena.tail[j].x=2*q(arena.tail[j].x>>1,flex);
            arena.tail[j].y=2+2*q((arena.tail[j].y>>1)-1,flex);
        }
    }
    ray_project(v,arena.hinge+1,arena.tail,arena.pts,arena.space,projection);
}

static inline void pin(Sprite *s, u16 index, s16 x,s16 y, u16 code)
{
    s[index].y=y+124;
    s[index].x=x+124;
    s[index].tile=code;
    s[index].link=index+1;
}

static inline void lamp(Sprite *s, u16 index, u16 id, u16 tile)
{
    const Point *p=arena.pts+id;
    pin(s,index,p->x,p->y,LIGHT|tile);
    if (tile==LAMP_SUN || tile==LAMP_FLARE) {
        s[index].link|=0x800;
        s[index].x-=8;
    }
}

static void rig(u16 t, u16 page, u16 accent)
{
    Sprite *s=arena.page[page].lamp;
    const View *v=&arena.view;
    u16 sideLamp = accent>=0xb0?LAMP_FLARE:LAMP_ICE;
    u16 eye = v->distance>440?LAMP_LENS:LAMP_EYE;
    lamp(s,0,GEO_L_TIP,sideLamp);
    lamp(s,1,GEO_R_TIP,sideLamp);
    lamp(s,2,GEO_L_RIDGE,eye);
    lamp(s,3,GEO_R_RIDGE,eye);
    lamp(s,4,GEO_L_HORN,LAMP_BEACON);
    lamp(s,5,GEO_R_HORN,LAMP_BEACON);
    lamp(s,6,GEO_L_HOOK,LAMP_ICE);
    lamp(s,7,GEO_R_HOOK,LAMP_ICE);
    lamp(s,8,GEO_KEEL,accent>=0xd0?LAMP_SUN:LAMP_PORT);
    if(t>=1132) for(u16 k=2;k<8;k++) s[k].y=0;
    for(u16 j=0;j<2;j++) {
        const Point *wing=arena.pts+j*(GEO_R_HORN-GEO_L_HORN);
        Point *edge=arena.page[page].edge.side[j];
        edge[0]=wing[GEO_L_HORN];
        edge[1]=wing[GEO_L_JAW];
        edge[2]=wing[GEO_L_EDGE];
        edge[3]=wing[GEO_L_WRIST];
        edge[4]=wing[GEO_L_TIP];
    }

    Point p=arena.pts[GEO_ROOT], next;
    for (s16 j=1;j<=LINKS;j++) {
        next=arena.pts[GEO_POINT_COUNT+j-1];
        s16 dx=next.x-p.x, dy=next.y-p.y;
        u16 flags=DIM;
        if(dx<0) {dx=-dx; flags|=0x800;}
        if(dy<0) {dy=-dy; flags|=0x1000;}
        u16 shape=link_angle[((dy&31)<<5)|(dx&31)];
        u16 n=9+j;
        s16 shift=shape>=128?120:124;
        s[n].x=shift+((p.x+next.x)>>1);
        s[n].y=shift+((p.y+next.y)>>1);
        s[n].tile=flags|(LAMP_LINK8+(shape&127));
        s[n].link=(n+1)|(shape>=128?0x500:0);
        p=next;
    }
    pin(s,9,p.x,p.y,DIM|LAMP_TIP);
    if(arena.ascend && t>=417) {
        /* Reflection of the articulated tail. Keep the low priority so
           the glints can skip over these links as they do over the hull. */
        Sprite *r=arena.page[page].echo;
        for (u16 j=0;j<=LINKS;j++) {
            u16 code=s[9+j].link;
            r[j].y=512-(code&0x100?16:8)-s[9+j].y;
            r[j].x=s[9+j].x+(wave(t*3+r[j].y*4)>>7);
            r[j].tile=s[9+j].tile^0x3000;
            r[j].link=(code&0xf00)|(j<LINKS?ECHO_START+j+1:0);
        }
    }
    s16 world=t+(v->toward.y>>1)-v->y;
    s16 left=(world+(v->toward.x>>1)+(arena.hinge[2].y>>1))&255;
    s16 right=(world-(v->toward.x>>1)+(arena.hinge[6].y>>1))&255;
    for(u16 k=0;k<11;k++) {
        arena.shades[k]=ray_shade[k]+left;
        arena.shades[k+16]=ray_shade[k]+right;
    }
}

static void allocate(u16 index, u16 t)
{
    Drawing *p=&arena.page[index];
    u16 top=0,bottom=STRIPS;
    while (top<STRIPS && !arena.extent[top].hi) top++;
    while (bottom && !arena.extent[bottom-1].hi) bottom--;
    if(top==STRIPS) bottom=STRIPS;
    p->reflected=arena.ascend && t>=417;
    if(p->reflected) bottom=STRIPS;
    p->first=top<p->lo?top:p->lo;
    p->rows=(bottom>p->hi?bottom:p->hi)-p->first;
    u16 prior=p->hi;
    s16 dirty=prior-p->lo;
    p->lo=top;
    p->hi=bottom;
    u16 limit=arena.ascend?LIFT_LIMIT:TILE_LIMIT;
    p->base=1+index*limit;
#if LINK_MAELSTROM
    if (!arena.ascend && t>=1068) {
        /* The distant ray fits either side of the final 220 pattern
           slots. The complete vortex can take the first 388. */
        limit=110;
        p->base=389+index*limit;
    }
#endif
#if LINK_DAYBREAK
    /* Once the ray is distant both pages fit in one vertical blank.
       Keep the two name tables, and hand the low patterns to the sea. */
    if (arena.ascend && t>=696) {
        p->base=FAR_BANK;
        limit=64;
    }
#endif
    s16 n=ray_layout(arena.extent,p->map[0],p->pat,arena.rows,0x8000|p->base,
                     limit,p->map+prior,dirty);
    if(n<0) {
        TRACE(ray_large,ray_large+1);
        p->count=0;
        ray_clear(&p->map[STRIPS],MAP_BYTES/32);
        return;
    }
    p->count=n*32;
    TRACE(ray_cells,n);
    ray_clear(p->pat+n*8,n);
    if(p->reflected) ray_mirror(p->map[0]);
}

/* Two small flocks cross the sun while glints run over the reflection. */
static void spray(Sprite *s, u16 t, s16 sun)
{
    for (u16 i=0;i<8;i++) {
        u16 a=t+i*57;
        s[i].y=136+((i*19)&31)+(wave(a)>>6);
        s16 drift=t-416-(i&3)*11+(i>>2)*147;
        if(drift>=360) drift-=392;
        if(t>640 && i>=4) {
            drift+=(mul(t-640,t-640)*5)>>8;
            if(drift>350) drift=350;
        } else if(t>720) drift+=(t-720)>>1;
        s[i].x=120+drift;
        s[i].tile=LIGHT|(LAMP_GULL+((a>>3)&3));
        s[i].link=LAMPS+i+1;
    }
    for (u16 i=0;i<16;i++) {
        static const u16 bands[16]={1,37,74,16,53,90,27,64,11,48,85,32,69,6,43,80};
        u16 a=t*3+i*53;
        u16 k=(a>>4)&7;
        if(k>=4) k=7-k;
        s[8+i].y=252+bands[i];
        s[8+i].x=sun+120+(wave((t>>1)+i*93)>>2)+(wave(a)>>5);
        s[8+i].tile=LIGHT|(LAMP_GLINT+2*k);
        s[8+i].link=0x400|(LAMPS+9+i);
    }
}

/* The airborne camera levelled out. Settle the separately scrolling
   cloud banks and the ripples onto the next shot's sampling grid.
   The displacement is under 80 pixels and the ease lasts 16 fields,
   so both the product and its rounded shift fit in a signed word. */
static inline s16 settle(s16 delta,s16 phase)
{
    s16 n=mul(delta,phase)+8;
    return n>>4;
}

static void level_horizon(u16 *line,u16 t)
{
    s16 phase=t<767 ? 767-t : 0;
    for (u16 i=0;i<128;i++) line[i]=1002+settle(line[i]-1002,phase);
    for (u16 i=128;i<224;i++) line[i]=984+settle(line[i]-984,phase);
}

static const s16 ray_still[40];
static const s16 depth[10]={14,14,9,9,7,5,4,3,2,1};

/* Is C to the right of the line from A to B? */
static inline s32 side(const Point *a,const Point *b,const Point *c)
{
    return mul(b->x-a->x,c->y-a->y)-mul(b->y-a->y,c->x-a->x);
}

/* One face behind each shoulder is covered by its two neighbours unless
   the corner between them stands out. List the faces without it. */
static const s16 *faces(void)
{
    const Point *p=arena.pts;
    s16 *run=arena.runs,n=-1;
    if(side(p+GEO_L_MID,p+GEO_L_TAPE,p+GEO_L_ELBOW)<0 &&
       side(p+GEO_L_TAPE,p+GEO_L_TRAIL,p+GEO_L_ELBOW)<0) {
        *run++=GEO_L_SPARE-1;
        n=-GEO_L_SPARE-2;
    }
    if(side(p+GEO_R_MID,p+GEO_R_TAPE,p+GEO_R_ELBOW)>0 &&
       side(p+GEO_R_TAPE,p+GEO_R_TRAIL,p+GEO_R_ELBOW)>0) {
        *run++=GEO_R_SPARE+n;
        n=-GEO_R_SPARE-2;
    }
    *run++=GEO_FACE_COUNT+n;
    *run=-1;
    return arena.runs;
}

/* The pilot hears the bend before the next polygon redraw. Tint just
   the metal on every field. The other three banks retain the beat. */
static void illuminate(const u16 *ink,u16 t)
{
    u16 level=solo_level;
    s16 edge=(arena.ascend?684:1056)-t;
    if(level && t>12 && edge>0) {
        if(level>t-12) level=t-12;
        if(level>edge) level=edge;
        u16 tone=17*((level-1)>>3)+8+(solo_bend>>2);
        cram(0,ray_chord[tone],32);
        cram(32,ink+16,96);
    } else cram(0,ink,128);
}

/* Plane A holds nothing but the hull, so its columns are free to move. */
static inline const s16 *columns(u16 block)
{
    return block<2?arena.column[block]:ray_still;
}

/* Both poses are known before the first refresh of a new one. Prepare the
   two pictures between them. */
static void glide(u16 page)
{
    const Drawing *p=&arena.page[page^1];
    ray_glide(arena.pose[arena.pts==arena.pose[0]],arena.pts,arena.band,arena.column);
    /* Two spare lines of cells on either side, in whole bands. */
    s16 from=(p->lo-1)>>1,to=(p->hi+2)>>1,end=arena.columns?14:8;
    if(from<0) from=0;
    if(to>end) to=end;
    if(from>=to) from=to-1;
    arena.lean_from=from<<4;
    arena.lean_size=(to-from)<<5;
    ray_lean(arena.lean[0]+(to<<4),arena.lean[1]+(to<<4),arena.band+to,to-from);
    ray_lights(p->lamp,arena.page[page].lamp,arena.water[0].lamp,arena.water[1].lamp,
               arena.band,arena.columns?arena.column[0]:ray_still,LINKS+1);
}

static void breach(Water *w, u16 t,u16 shade,u16 light,u16 scroll,u16 block)
{
    u16 g=t<96?third(t>>2):t<336?8:t<384?8+third((t-336)>>1):t<416?16+(t-384)/4:24;
    if(t>=704) {
        const u16 *panel=ray_air[(t-704)>>3];
        cram(0,panel,32);
        cram(32,ray_lit[g*4+shade]+16,64);
        cram(96,panel+16,32);
    } else if(light) illuminate(ray_lit[g*4+shade],t);
    if(t<384) {
        s16 phase=t<96?t:t<288?2*t-96:3*t-384;
        for(u16 k=0;k<10;k++) {
            s16 z=-(s16)third(mul(phase,depth[k]));
            w->shaft[k*2]=0;
            w->shaft[k*2+1]=z;
            w->shaft[38-k*2]=0;
            w->shaft[39-k*2]=z;
        }
        if(arena.columns) ray_lift_plane(w->shaft,columns(block));
        vsram(0,w->shaft,80);
        ray_charge(w->motes,t);
    } else {
        /* The rising camera reveals sky at the vertical map wrap. Both
           textures are already resident. Replace two rows per eight pixels,
           including the water, and recover all rows even if PAL skips a tick. */
        const u8 *sky=ray_lift+LIFT_MAP+4096;
        if(arena.sky_rows<16) {
            u16 n=1+((t-384)>>1);
            if(n>16) n=16;
            if(n>arena.sky_rows) {
                u16 k=arena.sky_rows;
                u16 a=(32-n)*128;
                if(!k) {
                    reg(11,3);
                    reg(7,31); /* white through the eclipse aperture */
                }
                vram(PLANE_B+a,sky+a,128*(n-k));
                vram(PLANE_B+k*128,sky+k*128,128*(n-k));
                if(n<15) vram(PLANE_B+n*128,ray_foam,sizeof(ray_foam));
                arena.sky_rows=n;
            }
        }
        w->shaft[0]=0;
        w->shaft[1]=t<416?-(s16)((t-383)*4):-132;
        vsram(0,w->shaft,4);
        if(t<416) {
            /* A moving lens straddles the crest. Its first 24 samples are
               calm, restoring the preceding scanlines as the foam falls. */
            s16 top=4*(t-383)+8*arena.sky_rows-52;
            s16 y=top<0?0:top, end=top+80;
            if(end>224) end=224;
            if(end>y) vram(HSCROLL+y*4,ray_surge+(y-top),(end-y)*4);
            ray_charge(w->motes,t);
        } else {
            s16 pan=q(28,wave((t-416)>>1));
            ray_ocean(w->lines,1008+pan,t*3);
            if (t>=752) level_horizon(w->lines,t);
            vram_step(scroll+2,w->lines,448,4);
            vram_step(scroll+512,w->lines+224,192,4);
            spray(w->motes,t,155+pan);
        }
    }
}

#if LINK_ASCENT
/* There is a whole half of the ascent before the surface appears.
   Bring it in sixteen patterns at a time behind the live shaft. */
static void surface_prime(void)
{
    u16 k=arena.arrival-1;
    if(!k) vram_clear(0xce00,512);
    if(k<43) {
        u16 offset=k<<9;
        vram(512*32+offset,ray_sun+offset,k==42?256:512);
    } else if(k<49) {
        u16 offset=(k-43)<<9;
        vram(1192*32+offset,ray_tide+offset,k==48?256:512);
    } else {
        static const u16 base[]={1392,1456,1488,1648,1777};
        if(k!=49 && k!=52) vram(base[k-49]*32,ray_tide+88*32+((k-49)<<9),k==53?480:512);
    }
    arena.arrival=k==53?0:k+2;
}
#endif

#if LINK_DAYBREAK
/* The ray's last bank starts at F800. The sprites and line scroll
   relocate together so F000..F7ff can become the new sky name table.
   One small transfer per physical field, independent of PAL song skips. */
static void crossing(void)
{
    u16 n=arena.landing-1;
    if(n<8) {
        u16 offset=n<<10;
        vram(32+offset,day_sprites+offset,n==7?sizeof(day_sprites)-7168:1024);
    } else if(n<16) {
        u16 offset=(n-8)<<10;
        vram(256*32+offset,day_strips+offset,1024);
    } else if(n<18) {
        u16 offset=(n-16)*768;
        vram(1408*32+offset,day_corona+offset,768);
    } else if(n<20) {
        u16 offset=(n-18)<<10;
        vram(0xf000+offset,day_sky+2048+(offset>>1),1024);
    } else if(n==20) {
        /* Nine empty water rows. The last three still hold the gulls. */
        vram_clear(0xd800,1152);
    } else return;
    arena.landing++;
}
#endif

/* Two moving highlights follow the *visible* articulations even while
   the other hull is being built. At the surface, follow the real wave
   offset of the line where each reflected highlight lands. */
static void current(Water *w,u16 t,u16 k3)
{
    Sprite *s=w->motes+MOTES;
    s[-1].link=(s[-1].link&0xf00)|(LAMPS+MOTES);
    u16 clock=(!arena.ascend && t>=768)?(t-768)>>1:t;
    u16 p=512-2*cosine(third(clock*16));
    for(u16 j=0;j<2;j++) {
        if(j && !arena.ascend && t>=384 && t<768) p=1024-p;
        u16 k=p==1024?3:p>>8;
        const Point *a=arena.visible.side[j]+k;
        s16 f=p-(k<<8);
        s16 x=a[0].x+q(a[1].x-a[0].x,f);
        s16 y=a[0].y+q(a[1].y-a[0].y,f);
        if(k3<2) {
            u16 row=y>>4,col=x>>4;
            if(row<14) x+=arena.band[row][k3];
            if(arena.columns && col<20) y-=arena.column[k3][col];
        }
        s[j].x=x+116;
        s[j].y=y+124;
        s[j].tile=LIGHT|(j?LAMP_SUN:LAMP_FLARE);
        s[j].link=0x800|(j && !arena.surfaced?0:LAMPS+MOTES+j+1);
        if(arena.surfaced) {
            u16 row=256-y;
            s16 shift=row>=128 && row<224?((w->lines[224+row-128]+512)&1023)-512:0;
            s[j+2].x=x+116+shift;
            s[j+2].y=row+124;
            s[j+2].tile=s[j].tile^0x9000;
            s[j+2].link=0x800|(LAMPS+MOTES+j+3);
        }
    }
}

#if LINK_MAELSTROM
_Static_assert(sizeof(Stage)<=36864,"vortex overlaps geometry");
extern void maelstrom_prepare(void);
extern u16 maelstrom_pull(u16 t,u16 moving);

/* The ray is now small enough to leave the plane entirely. Its existing
   span rasterizer wrote consecutive characters for each row. Group four
   at a time into wide single-row sprites, between the lights and tail. */
static void release_plane(Drawing *p)
{
    u16 n=0;
    for (u16 y=p->lo;y<p->hi;y++) {
        const u16 *row=p->map[y];
        u16 x=0;
        while (x<40 && !row[x]) x++;
        while (x<40 && row[x] && n<32) {
            u16 width=1;
            while (width<4 && x+width<40 && row[x+width]) width++;
            Sprite *s=arena.hull+n;
            s->x=128+x*8;
            s->y=128+y*8;
            s->tile=row[x];
            s->link=((width-1)<<10)|(ECHO_START+n+1);
            x+=width;
            n++;
        }
    }
    if (n) {
        arena.hull[n-1].link=(arena.hull[n-1].link&0xf00)|9;
        p->lamp[8].link=(p->lamp[8].link&0xf00)|ECHO_START;
        vram(SAT+ECHO_START*8,arena.hull,n*8);
    }
    if (!arena.departed) reg(2,0);
    arena.departed=1;
}
#endif

/* Paint the faces that the last pose had no time for. */
static void finish_hull(void)
{
    if(arena.rest!=arena.stop) {
        ray_paint(arena.rest,arena.stop,arena.rows);
        arena.rest=arena.stop;
    }
}

/* The snow races by in the middle of the scene. */
static inline u16 snow(u16 t)
{
    return t<384?t:t<768?3*t-768:t+768;
}

static void upload(u16 page, u16 block,u16 t)
{
    const Drawing *p=&arena.page[page];
    /* The first of the three also carries the map, and the reflection
       above the sea needs twice as many rows. */
    const u16 first=arena.ascend?1024:1536;
    const u16 offset=block==0?0:block==1?first:first+3456;
    u16 limit=block==0?first:block==1?3456:5248;
    if (!block && p->rows
#if LINK_MAELSTROM
        && !arena.departed
#endif
    )
        vram(PLANE_A-page*8192+p->first*128,p->map[p->first],p->rows*128);
    u16 sat=SAT,scroll=HSCROLL;
#if LINK_DAYBREAK
    if (p->base==FAR_BANK) {
        if (block==2 && p->count) vram(FAR_BANK*32,p->pat,p->count);
        if (arena.landing) crossing();
        else if (t>=704 && block==2) {
            arena.landing=1;
            reg(5,0x5c);
            reg(13,0x2f);
            vram_clear(0xbc00,1024);
        }
        if (arena.landing) { sat=0xb800; scroll=0xbc00; }
    } else
#endif
    if (p->count>offset) {
        u16 size=p->count-offset;
        if (size>limit) size=limit;
        vram(p->base*32+offset,(const u8 *)p->pat+offset,size);
    }
    if(block==2) {
        arena.surfaced=p->reflected;
        arena.visible=p->edge;
#if LINK_MAELSTROM
        if (!arena.ascend && t>=1092) release_plane(&arena.page[page]);
        else
#endif
        reg(2,0x30-page*8);
        vram(sat,p->lamp,sizeof(p->lamp));
        if(p->reflected) vram(sat+ECHO_START*8,p->echo,sizeof(p->echo));
    }
    Water *w=&arena.water[block];
    u16 p0=pulse(t);
    u16 shade=((p0&15)>10)+((p0>>4)>5)+((p0>>4)>10);
    /* Keep the backdrop fully black until the first visible VBlank. */
    u16 light=t || block==2;
    if(arena.ascend) {
        breach(w,t,shade,light,scroll,block);
        /* The last sea patterns live below the two maps of the hull. Bring
           them in once its columns are still, just before the surface. */
        if(arena.tide && !arena.columns && t>=300) {
            if(block==1) vram(1392*32,ray_tide+88*32,512);
            if(block==2) {
                vram(1648*32,ray_tide+88*32+3*512,512);
                arena.tide=0;
            }
        }
#if LINK_ASCENT
        if(arena.arrival && block==1) surface_prime();
#endif
    } else {
#if LINK_MAELSTROM
        if (t<1078 || !maelstrom_pull(t,arena.departed))
#endif
        {
            /* Interpolate before rounding. Holding the camera for two
               fields made the whole surface lurch past its own ripples. */
            s16 drift=wave(t>>1)+wave((t+1)>>1);
            w->v=10+((drift+32)>>6);
            ray_scroll(w->lines,1024-96-16+q(35,drift),w->v,t);
            vram_step(HSCROLL+2,w->lines,448,4);
            if(arena.columns) {
                ray_columns(w->shaft,columns(block),w->v);
                /* Some consoles take the leftmost strip from the AND of
                   the last pair. Give them the city's own offset. */
                w->shaft[38]=-1;
                vsram(0,w->shaft,80);
                if(t<9) reg(11,7);
            } else {
                if(arena.surfaced==0 && t>=GLIDE_END && t<GLIDE_END+6) { reg(11,3); vsram(0,ray_still,2); }
                vsram(2,&w->v,2);
            }
        }
        u16 g=t<320?0:t<384?((t-320)>>3):t<704?8:t<768?8+((t-704)>>3):16;
        if(light) illuminate(ray_grades[g*4+shade],t);
        /* The second update of a pose also prepares the third. */
        u16 clock=snow(t),show=t+(arena.gliding && block==1);
        u16 cut=show>=384 && show<768?406:512;
        if(arena.gliding && block) {
            if(block==1) {
                u16 last=snow(t+1);
                ray_motes_pair(arena.water[0].motes,w->motes,arena.water[2].motes,
                               last,cut,last-snow(t-1));
            }
        } else ray_motes(w->motes,clock,cut);
    }
    current(w,t,arena.gliding?block:2);
    if(arena.gliding && block<2) vram(sat,w->lamp,sizeof(w->lamp)+sizeof(w->motes));
    else vram(sat+LAMPS*8,w->motes,sizeof(w->motes));
    if(arena.gliding) {
        u16 to=scroll+arena.lean_from*4;
        if(block<2) vram_step(to,arena.lean[block]+arena.lean_from,arena.lean_size,4);
        else vram_clear_step(to,arena.lean_size,4);
    }
#if LINK_DAYBREAK
    /* SAT link and Y mirrors update at the old register address during
       this blank. Give them the same contents as the incoming table. */
    if(arena.landing==1) {
        vram(SAT,p->lamp,sizeof(p->lamp));
        vram(SAT+LAMPS*8,w->motes,sizeof(w->motes));
        vram(SAT+ECHO_START*8,p->echo,sizeof(p->echo));
    }
#endif
}

static void reset_state(u16 ascend)
{
#if LINK_MAELSTROM
    arena.departed=0;
#endif
    arena.ascend=ascend;
    arena.sky_rows=0;
    arena.ready=arena.surfaced=0;
    arena.pts=arena.pose[0];
    arena.rest=arena.stop=0;
    arena.tide=ascend;
    arena.landing=arena.tail_phase=arena.arrival=0;
    arena.page[0].count=0;
    arena.page[0].base=1;
    for(u16 i=0;i<2;i++) {
        arena.page[i].lo=STRIPS;
        arena.page[i].hi=arena.page[i].rows=arena.page[i].reflected=0;
    }
    memset(arena.page[0].lamp,0,sizeof(arena.page[0].lamp));
    memset(&arena.visible,0,sizeof(arena.visible));
    ray_clear(&arena.page[0].map[STRIPS],MAP_BYTES/32);
    ray_clear(&arena.page[1].map[STRIPS],MAP_BYTES/32);
}

static void start(u16 ascend)
{
    period=3;
    reset_state(ascend);
    vram_clear(0xa000,3584); /* spare name table, updated by dirty row */
    vram(0xd000,ray_sprites,4096);
    if (ascend) {
        reg(11,7);
        vram(449*32,ray_lift,63*32);
        vram(0xf800,ray_lift+63*32,64*32);
        vram(512*32,ray_sun,680*32);
        surface_tiles(ray_tide);
        vram_clear(0xae00,512);
        vram_clear(0xce00,512);
        vram(PLANE_B,ray_lift+LIFT_MAP,4096);
    } else {
        vram(609*32,ray_city,671*32);
        vram_clear(0xae00,128);
        vram_clear(0xaf80,128);
        vram(1396*32,ray_city+671*32,8*32);
        vram(1408*32,ray_city+679*32,128*32);
        vram(1652*32,ray_city+807*32,8*32);
        vram(1940*32,ray_city+815*32,12*32);
        vram(1980*32,ray_city+827*32,4*32);
        vram(PLANE_B,ray_city+831*32,4096);
        vram(0xf800,ray_sprites+4096,2048);
    }
}

static inline void first_pose(u16 page)
{
    const Drawing *first=&arena.page[page];
    if(first->rows)
        vram(PLANE_A-page*8192+first->first*128,first->map[first->first],first->rows*128);
    if(first->count) vram(first->base*32,first->pat,first->count);
}

#if LINK_GEOMETRY || LINK_ASCENT
/* Both approaches have four free fields in the outgoing shot for
   painting the first hull. The song is still in the previous part. */
static void prepaint(u16 ascend,u16 step)
{
    if(!step) reset_state(ascend);
    if(step==1) {
        transform(3);
        rig(3,1,pulse(768+3));
    }
    if(step==(ascend?1:2))
        arena.ready=ray_gather(arena.pts,shell,arena.tris,arena.extent,
                               arena.shades,faces())-arena.tris;
    if(step==2) {
        allocate(1,3);
        /* The second pass starts closer to the camera. Split the spans
           at a triangle boundary so neither field needs a long blank. */
        if(ascend && arena.page[1].count)
            ray_paint(arena.tris,arena.tris+third(arena.ready),arena.rows);
    }
    if(step==3) {
        if(arena.page[1].count)
            ray_paint(arena.tris+(ascend?third(arena.ready):0),arena.tris+arena.ready,arena.rows);
        arena.ready=1;
    }
}
#endif

#if LINK_GEOMETRY
#include "inlet.h"
_Static_assert(sizeof(Stage)<=INLET_BASE, "ray and inlet overlap");

void geometry_prefetch(u16 step)
{
    prepaint(0,step);
}

void geometry_join(void)
{
    period=3;
}
#endif

void geometry_draw(u16 t)
{
    u16 began=vtimer;
#if LINK_MAELSTROM
    if (!arena.ascend) {
        if (!t) maelstrom_prepare();
        if (period==1) {
            finish_hull();
            upload(arena.ready,1,t);
            return;
        }
        if (t>=1146) period=1;
    }
#endif
    TRACE(ray_start,CLOCK);
    TRACE(ray_t,t);
    u16 p=arena.ready;
    arena.columns=t>=6 && t<(arena.ascend?381:GLIDE_END);
    arena.gliding=arena.columns || (arena.ascend && t>=423 && t<693);
    if(arena.gliding) glide(p);
#if LINK_GEOMETRY
    if (!arena.ascend && !t && p) {
        first_pose(1);
        upload(1,2,0);
        TRACE(ray_finish,CLOCK);
        return;
    }
#endif
    upload(p,0,t?t-2:0);
    slice_async();
    /* The batch leaves in the next blank, well after this is done. */
    finish_hull();
    arena.pts=arena.pose[arena.pts==arena.pose[0]];
    transform(t+3);
    TRACE(ray_shape,CLOCK);
    /* The second update needs nothing from the new pose. Send it at the
       first stop after the blank that took the one before. */
    u16 sent=0;
    if(!pending) {
        upload(p,1,t?t-1:0);
        slice_async();
        sent=1;
    }
    rig(t+3,p^1,pulse(t+3));
    TRACE(ray_spans,0);
    Triangle *end=ray_gather(arena.pts,shell,arena.tris,arena.extent,arena.shades,faces());
    TRACE(ray_prims,end-arena.tris);
    TRACE(ray_setup,CLOCK);
    if(!sent && !pending) {
        upload(p,1,t?t-1:0);
        slice_async();
        sent=1;
    }
    allocate(p^1,t+3);
    TRACE(ray_draw,CLOCK);
    if(!sent) {
        upload(p,1,t?t-1:0);
        slice_async();
    }
    TRACE(ray_before,CLOCK);
    if (arena.page[p^1].count) {
        /* Paint the last faces only while there is time for the final
           upload. This picture is not due for another three refreshes. */
        Triangle *part=end-LAST_FACES;
        if(part<arena.tris) part=arena.tris;
        ray_paint(arena.tris,part,arena.rows);
        while(part<end) {
            u16 late=(u16)vtimer-began, line=VLINE;
            if(t && (late>2 || (late==2 && line>=LAST_LINE && line<224))) {
                arena.rest=part;
                arena.stop=end;
                break;
            }
            Triangle *next=part+4;
            if(next>end) next=end;
            ray_paint(part,next,arena.rows);
            part=next;
        }
    }
    if(!t) {
        /* The first, distant pose fits in a single blank. Let it appear
           with the opening note while the three-way pipeline fills. */
        first_pose(p^1);
    }
    upload(t?p:p^1,2,t);
    arena.ready=p^1;
    TRACE(ray_finish,CLOCK);
}

void geometry_init(void) { start(0); }
void ascent_init(void) { start(1); }

#if LINK_ASCENT
/* The inner shaft starts in the chamber's two free banks. E000..E27F
   is still in use by the travelling flares until the rails withdraw. */
void ascent_prime(u16 step)
{
    if(step<4) {
        u16 offset=step<<9;
        vram(0xf800+offset,ray_lift+63*32+offset,512);
    } else {
        u16 offset=640+((step-4)<<9);
        vram(PLANE_B+offset,ray_lift+LIFT_MAP+offset,step==10?384:512);
    }
}

/* Four short setup steps. Compiling them for size frees two kilobytes. */
__attribute__((optimize("Os")))
void ascent_open(u16 step,u16 t,const u16 *panel)
{
    prepaint(1,step);
    Water *w=&arena.water[2];
    Sprite *s=(Sprite *)w->lines;
    Drawing *p=&arena.page[1];
    u16 remaining=768-t;
    u16 drop=remaining*18;
    if(step<2) {
        /* Turn the old B surface into a foreground iris. Slice open a
           wider gap with vertical DMA while the two side panels retreat. */
        for(u16 i=0;i<14;i++) {
            s[i].y=128+32*(i>>1);
            s[i].link=0xf00|(i==13?0:i+1);
            s[i].tile=(i&1?0xe800:0xe000)|panel[i>>1];
            s[i].x=i&1?416+12*step:128-12*step;
        }
        vram(SAT,s,14*8);
        if(!step) {
            static const s16 pan[]={-224,0};
            /* The chamber leaves a dirty name table behind. The first
               full overwrite goes out after page 1 becomes visible. */
            arena.page[0].lo=0;
            arena.page[0].hi=STRIPS;
            vram(449*32,ray_lift,63*32);
            vram(PLANE_B,ray_lift+LIFT_MAP,640);
            vram(HSCROLL,pan,4);
            vram(0xd000,ray_sprites,1024);
            cram(32,ray_lit[0]+16,64);
            reg(4,7);
            reg(11,4);
            reg(12,0x81);
            for(u16 x=38;x<58;x++) vram_clear_step(PLANE_A+x*2,56,128);
        } else {
            for(u16 x=0;x<4;x++) {
                vram_clear_step(PLANE_A+(34+x)*2,56,128);
                vram_clear_step(PLANE_A+(58+x)*2,56,128);
            }
            vram(0xd400,ray_sprites+1024,3072);
            vram_clear(HSCROLL+4,892);
        }
    } else if(step==2) {
        /* Share the shaft on both planes for one field. Page 1 will
           scroll up from beneath the display, including four spare rows. */
        reg(2,0x38);
        reg(11,7);
        vram_clear(HSCROLL,4);
        vram_clear(SAT,8);
        vram(0xa000,p->map,MAP_BYTES);
        vram_clear(0xae00,512);
    } else {
        if(step==3) {
            vram(p->base*32,p->pat,p->count);
            reg(2,0x28);
            cram(0,ray_lit[0],128);
        }
        for(u16 i=0;i<LAMPS;i++) {
            s[i]=p->lamp[i];
            s[i].y+=drop;
        }
        ray_charge(s+LAMPS,t-768);
        vram(SAT,s,(LAMPS+MOTES)*8);
    }
    for(u16 k=0;k<10;k++) {
        u16 z=third(mul(remaining,depth[k]));
        w->shaft[k*2]=w->shaft[38-k*2]=step<2?0:step==2?z:-drop;
        w->shaft[k*2+1]=w->shaft[39-k*2]=z;
    }
    vsram(0,w->shaft,80);
}

void ascent_join(void)
{
    period=3;
    arena.arrival=1;
}
#endif

void ascent_draw(u16 t)
{
#if LINK_ASCENT
    if(!t && arena.arrival) {
        upload(1,2,0);
        return;
    }
#endif
#if LINK_DAYBREAK
    if (period==1) {
        /* Present the final projected hull a piece at a time. Remaining
           fields still have independent glints, reflections and scroll. */
        u16 k=arena.tail_phase++;
        finish_hull();
        upload(arena.ready,k>2?1:k,t);
        return;
    }
#endif
    geometry_draw(t);
#if LINK_DAYBREAK
    if(t>=762) period=1;
#endif
}
