/* Through the drowned temple. The two-pixel cursors sample individual
   joints on a travelling body wave. Column residency leaves most of
   the VBlank budget for the guardian's changing silhouette. */
#include "fx.h"
#include "temple.h"

extern void koi_blit(const void *src,void *dst,const s16 *offset,u16 rows);

extern void reef_lines(void *to,const s16 *surface,s16 camera,s16 near,const s16 *bend);
typedef struct { s16 dx, dy; } Step;
typedef struct { s16 joint[8],top,bottom; } Panel;
extern void koi_pose(Panel *out,const Step *step,const void *tex);
typedef struct {
    Sprite s[80];
    u16 next,half,stage,page;
    u16 halo[16];
    s16 line[2][257][2],surge[384];
    s16 shift[224][2],bend[320],inverse[41],tangent[41];
    Step step[20];
    Panel panel[10];
    u8 body[6400];
} Temple;
_Static_assert(sizeof(Temple)<=16384,"Temple and Current overlap");
#define T (*(Temple *)work)
#define FISH 1234
#define DUST 1434
#define SMALL 1444
#define EYE 1452

void temple_bend(void)
{
    for (u16 i=0;i<320;i++) T.bend[i]=((wave(3*i+3)+32)>>6)-((wave(3*i)+32)>>6);
}

void temple_prepare(void)
{
    lights_load(DUST);
    vram(SMALL*32,temple_data.minnow,sizeof temple_data.minnow);
    memset(T.shift,0,sizeof T.shift);
    vram(EYE*32,temple_data.pupil,sizeof temple_data.pupil);
    T.page=T.stage=0;
    memset(T.line,0,sizeof T.line);
    memset(T.surge,0,sizeof T.surge);
    for (s16 i=-8;i<56;i++) T.surge[i+256]=mul8(wave((i+4)*7),(56-i)>>3);
    T.next=44;
    T.half=0;
    for (s16 i=-20;i<=20;i++) {
        T.inverse[i+20]=div_u(65536,cosine(i));
        T.tangent[i+20]=product(wave(i),T.inverse[i+20])>>7;
    }
}

void temple_init(void)
{
    reg(12,0x89);
    cram(0,temple_data.palette,128);
    vram(PLANE_B,temple_data.map,4096);
    vram(32,temple_data.city,44*28*32);
    vram(PLANE_A,temple_data.coral,4096);
    vram(0xd000,temple_data.fan,4096);
    temple_bend();
    temple_prepare();
}

#if LINK_TEMPLE
void temple_join(void)
{
    static const u16 flat[2]={0,0};
    vsram(0,flat,4);
}
#endif

static void city(u16 t,s16 camera)
{
    u16 col=T.next;
    if (col<64 && ((camera>>3)+42>=col || T.half)) {
        u16 mark=T.half;
        u16 start=32+((col-44)*896);
        vram(start+mark,temple_data.city[col]+mark,448);
        if (mark) T.next++;
        T.half^=448;
    }
    if (t>=680) return;
    s16 front=lo(608,camera*2+((9*t)>>4));
    u16 wind=(u8)(t*2);
    reef_lines(T.shift,temple_data.waves[t&63],-camera,-front-(wave(3*wind)>>6),T.bend+wind);
}

static u16 guardian(u16 n,u16 t,s16 climb)
{
    s16 left=338-(t-134)-(t-134)/5;
    s16 cy=64+mul8(wave(t),27)-climb;
    s16 pitch=cosine(t)>>6;
    s16 energy=wave(t*5)>>5;
    u16 used=0;
    for (u16 i=0;i<20;i++) {
        u16 p=i<<2;
        s16 angle=mul8(wave(t*4-p*4),2+(p>>3)+(p>>5));
        u16 a=20+limit(angle+pitch+(energy>>2),-20,20);
        T.step[i].dx=T.inverse[a];
        T.step[i].dy=T.tangent[a];
    }
    koi_pose(T.panel,T.step,temple_data.texture);
    for (u16 g=0;g<10;g++) {
        s16 x=left+(g<<4);
        const Panel *box=&T.panel[g];
        s16 top=box->top,bottom=box->bottom;
        if (bottom<=top || x<=-16 || x>=320) continue;
        u16 rows=(bottom-top+7)&~7;
        koi_blit((const u8 *)temple_data.texture+24+top,T.body+used,box->joint,rows);
        for (u16 k=0;k<rows;k+=32) {
            u16 h=lo(rows-k,32)>>3;
            u16 tile=FISH+(used>>5)+(k>>2);
            spr(T.s,n++,x,cy+top+k,HI|P3|tile,SHAPE(2,h));
        }
        used+=rows*8;
    }
    if (used) vram(FISH*32,T.body,used);
    return n;
}

extern u16 fish_school(Sprite *s,u16 n,s16 x,s16 y,u16 t,s16 pan);

#if LINK_TEMPLE
void temple_approach(u16 t,u16 first)
{
    /* The camera brushes the near fan. Rows 28..31 are blank,
       leaving room to bring it up from below the frame. */
    if(first) {
        vram(PLANE_A,temple_data.coral,4096);
        cram(0,temple_data.palette,128);
        reg(2,0x30);
        reg(7,0);
        reg(11,3);
        reg(12,0x89);
    }
    u16 remaining=768-t;
    u16 drop=remaining*remaining;
    T.halo[0]=-2*drop;
    T.halo[1]=0;
    vsram(0,T.halo,4);
    u16 wind=(u8)(t*2);
    reef_lines(T.shift,temple_data.waves[t&63],-6,-12-drop-(wave(3*wind)>>6),T.bend+wind);
    sat(T.s,fish_school(T.s,0,-122,69+(wave(t)>>4),t,6));
    vram(HSCROLL,T.shift,sizeof T.shift);
}
#endif

extern void refraction(void *v,const s16 *curve);
extern void arc_lines(void *v,void *h,s32 q,s32 dq,s16 slope,s16 pos);

static u16 stardust(u16 n,s16 cx,s16 cy,u16 time,s16 r,u16 base)
{
    for (u16 i=0;i<37;i++) {
        u16 h=(u8)(i*59+4*time);
        s16 distance=6+(product(h,h)>>8);
        if (distance>r-7) continue;
        u16 a=i*101+time+(h>>1);
        s16 x=cx-3+mul8(cosine(a),distance);
        s16 y=cy-3+mul8(wave(a),distance);
        if ((u16)(x+7)<327 && (u16)(y+7)<231)
            spr(T.s,n++,x,y,(HI|P1|base)+lo(h>>5,5),0);
    }
    return n;
}

static u16 awaken(u16 n,u16 t,s16 pan)
{
    s16 cx=349-pan, cy=92;
    if (t<576) {
        u16 frame=t<424 ? (t-384)/10 : t<540 ? 3 : 4+lo((t-540)/9,3);
        spr(T.s,n++,cx-12,cy-12,(HI|P3|EYE)+frame*9,SHAPE(3,3));
    }
    if (t>=556 && T.stage<2) {
        vram(FISH*32+T.stage*3200,temple_data.gate+1600*T.stage,3200);
        if (++T.stage==2) {
            /* Arm the counter while the fan is still in view. Even if
               the first H interrupt waits until the next field, the
               zero offsets on the idle page keep the city undisturbed. */
            stream_lines();
            raster(T.line[1]);
        }
    }
    if (t<566) return n;
    if (T.stage==2) {
        vram(PLANE_A,temple_data.aperture,4096);
        T.stage++;
    }
    u16 time=t<576 ? 0:t-576;
    s16 r=lo(((time*5)>>3)+(product(time,time)>>7),255);
    s16 (*v)[2]=T.line[T.page];
    T.page^=1;
    arc_lines(v,T.shift,product(r,r)-product(cy,cy),cy*2-1,0,(cx-256)<<7);
    if (r>4) refraction(v,T.surge+256-r);
    raster(v);
    if (t<576) return n;
    static const u16 sunset[16]={
        0,MD_RGB(0,0,1),FULL,MD_RGB(7,4,0),
        MD_RGB(0,0,2),MD_RGB(4,4,7),MD_RGB(6,1,1),MD_RGB(7,7,5),
        MD_RGB(7,6,3),MD_RGB(7,5,4),MD_RGB(7,3,1),MD_RGB(1,1,3),
        MD_RGB(2,1,4),MD_RGB(5,1,4),MD_RGB(7,7,5),0
    };
    u16 power=pulse(t)>>4;
    for (u16 i=0;i<16;i++) T.halo[i]=sunset[i];
    T.halo[5]=wash(sunset[5],power>>1);
    T.halo[13]=wash(sunset[13],power>>2);
    T.halo[3]=wash(sunset[3],power>>1);
    cram(96,T.halo,32);
    if (time<16) spr(T.s,n++,cx-12,cy-12,(HI|P3|EYE)+(7-(time>>2))*9,SHAPE(3,3));
    if (r>22) n=stardust(n,cx,cy,time,r,DUST);
    return n;
}

void temple_draw(u16 t)
{
#if LINK_CURRENT
    if (t>=724) {
        extern void current_rise(Sprite *s,u16 n,u16 stage,u16 t);
        u16 n=stardust(0,163,92,t-576,255,1008);
        current_rise(T.s,n,T.stage++-3,t);
        return;
    }
#endif
    s16 pan=6+mul8(256-cosine(lo(128,(t*3)>>4)),90);
    city(t,pan);
    u16 n=0;
    s16 climb=0;
    if (solo_level && t<638) {
        s16 force=lo(solo_level,638-t);
        climb=(force+3*playing_bend(force))>>2;
    }
    if (t>=134 && t<552) n=guardian(n,t,climb);
    if (t<638) n=fish_school(T.s+n,n,t+t/4-pan-116,69+(wave(t)>>4)-climb,t,pan);
    if (t>=384) n=awaken(n,t,pan);
    sat(T.s,n);
    vram(HSCROLL,T.shift,sizeof T.shift);
}
