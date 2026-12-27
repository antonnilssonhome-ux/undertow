/* The central portico becomes a window on the city. Both planes
   continue to fetch the same names until the last columns arrive. */
#include "../fx/temple.h"

typedef struct {
    u8 shaft[8][80],sill[256],gem[24][32];
    u16 tunnel[8][16];
} Portico;
extern const Portico portico;
extern void portico_scale(const u8 *src,const u16 *uv,u8 *dst,u16 width,const u32 *program);
extern void portico_shaft(const u8 *source,const u16 *uv,u8 *dst,u16 width);
enum { GATE=1233, SILL=1400, AXIS=170 };
typedef struct {
    Picture old;
    Sprite sat[80];
    u32 program[4*32+1];
    u32 pairs[256];
    u8 crown[43][80],marble[24][128];
    u16 uv[96];
    u16 map[32][64],column[44][28];
    u16 fade[4][32];
    u8 texture[4096];
    u16 top[22],bottom[22];
    u16 age,late,left,right,yaw,n,used,open;
} Passage;
#define G (*(Passage *)(work+28672))
_Static_assert(28672+sizeof(Passage)<=sizeof(work),"portico workspace");
_Static_assert(sizeof(Soundings)<=28672,"portico overlaps camera");
_Static_assert(TEMPLE==1441,"the unpacker reads the first arch");
_Static_assert(GATE*32+sizeof(G.texture)<=SILL*32,"portico tile overlap");

static inline u16 minimum(u16 a,u16 b) { return a<b?a:b; }
static inline u16 divide(u32 n,u16 by)
{
    __asm__ ("divu.w %1,%0" : "+d"(n) : "d"(by) : "cc");
    return n;
}

static __attribute__((noinline,noclone,optimize("O2"))) void unpack(
    const u8 *src,u32 *dst,u16 size,u16 step)
{
    /* Each original 4bpp pair AB contributes AA AB BB BC, where C
       is the first texel of its neighbour. Walk from right to left
       to carry C across both byte and tile boundaries. */
    const u8 *p=src+(size-1)*step;
    dst+=4*size;
    u16 next=p[3]&15;
    do {
        for(u16 i=4;i;i--) {
            u16 n=p[i-1];
            *--dst=G.pairs[n]|next;
            next=n>>4;
        }
        if(size>1) p-=step;
    } while(--size);
}

static __attribute__((noinline,optimize("Os"))) void tessellate(u16 phase)
{
    /* Expand the existing 32 x 96 arch and a small close-up inlay
       in five parts. The original sprite rows are 128 bytes apart
       as we step from one tile column to the next. */
    if(phase==1) {
        u32 value=0;
        u32 *lookup=G.pairs;
        for(u16 h=0;h<16;h++) {
            u32 row=value;
            for(u16 l=0;l<16;l++) {
                *lookup++=row;
                row+=0x11110;
            }
            value+=0x11100000;
        }
    } else {
        u16 j=phase-2;
        for(u16 y=j*12;y<minimum(43,12*j+12);y++) {
            const u8 *row=trench_patterns+512*(y>>5)+32*((y>>3)&3)+4*(y&7);
            u32 *dst=(u32 *)G.crown[y];
            dst[0]=dst[1]=dst[2]=0;
            dst[3]=row[0]>>4;
            unpack(row,dst+4,4,128);
        }
    }
    u16 start=phase==1?0:phase*6-9;
    for(u16 y=start;y<minimum(24,phase*6-3);y++)
        unpack(portico.gem[y],(u32 *)G.marble[y],8,4);
}

static inline void stone(s16 x,s16 y,u16 pattern,u16 shape)
{
    Sprite *s=G.sat+G.n++;
    s->x=x+128;
    s->y=y+128;
    s->pattern=pattern|0xe000;
    s->shape=shape|G.n;
}

static void mirror_strip(s16 x,s16 y,u16 width,u16 high,u16 tile)
{
    do {
        u16 span=minimum(4,width);
        u16 size=((span-1)<<10)|((high-1)<<8);
        stone(x,y,tile,size);
        x+=span*8;
        stone(2*AXIS-x,y,tile|0x800,size);
        tile+=span*high;
        width-=span;
    } while(width);
}

/* Destination x in pixels relative to the centre, scale in 8.8. */
static void stretch(s16 x,u16 width,u16 step,u16 extent)
{
    s16 q=(extent<<8)+x*step+(step>>1);
    for(u16 i=0;i<width*4;i++) {
        G.uv[i]=(q>>8)+((q+step)>>8);
        q+=step*2;
    }
}

static void gather(const u8 *source,u16 stride,s16 q,s16 dy,u16 width,u16 rows)
{
    /* A band shares its Y coordinates across every column. Emit
       the inner 68000 loop once, then reuse it across the strip.
       Rows are at most 32 high. A new source row costs four long
       instructions, a repeated one only a single long copy. */
    u32 *p=G.program;
    u16 prev=65535;
    do {
        s16 y=q;
        if(y<0) y=dy<0?-y:0;
        u16 offset=(y>>8)*stride;
        if(offset==prev) *p++=0x28ecfffc;  /* move.l -4(a4),(a4)+ */
        else {
            *p++=0x18e80000|offset;        /* move.b row(a0),(a4)+ */
            *p++=0x18e90000|offset;
            *p++=0x18ea0000|offset;
            *p++=0x18eb0000|offset;
            prev=offset;
        }
        q+=dy;
    } while(--rows);
    *(u16 *)p=0x4e75;                     /* rts */
    portico_scale(source,G.uv,G.texture+G.used,width,G.program);
}

static void colonnade(u16 radius)
{
    /* Two rows of sprites form a folding section of the shaft.
       Keep the central inlay on the line of sight and project the
       rings away from it as the camera passes the two columns. */
    u16 width=minimum(22,divide(61*radius+287,288));
    s16 shaft=width-divide(33*radius,288);
    if(shaft<=0) return;
    s16 x=-width*8;
    stretch(x,shaft,divide(3*4608+(radius>>1),radius),104);
    s16 advance=divide(10368+(radius>>1),radius);
    s16 q=24*256-(advance>>1);
    for(u16 pass=0;pass<2;pass++) {
        gather(G.marble[0],128,q,-advance,shaft,32);
        q-=32*advance;
        G.used+=128*shaft;
    }
    for(u16 k=0;k<4;k++) {
        u16 tile=GATE+(k==1||k==2?4*shaft:0)+(k>=2?0x1000:0);
        mirror_strip(x+AXIS,104+32*k,shaft,4,tile);
        mirror_strip(x+AXIS,72-32*k,shaft,4,tile^0x1000);
    }
}

static void vault(u16 radius,s16 cap,s16 floor)
{
    if(cap<=0) {
        colonnade(radius);
        return;
    }
    u16 step=divide(4608+(radius>>1),radius);
    u16 width=minimum(22,divide(32*radius+143,144));
    s16 x=-width*8;
    stretch(x,width,step,40);
    /* Crop at the water surface. The last row of the archivolt
       always abuts the first row of the shaft. */
    u16 h=(minimum(cap,divide(43*radius+17,18))+7)>>3;
    s16 y=cap-h*8;
    s16 q=43*256-h*8*step+(step>>1);
    while(h) {
        u16 run=1+((h-1)&3);
        u16 wide=width;
        if(q>=28*256) wide-=divide(14*radius,144);
        else if(q>=24*256) wide-=divide(6*radius,144);
        gather(G.crown[0],80,q,step,wide,run*8);
        q+=step*run*8;
        mirror_strip(x+AXIS,y,wide,run,GATE+(G.used>>5));
        y+=run*8;
        G.used+=32*wide*run;
        h-=run;
    }
    s16 shaft=width-divide(16*radius,144);
    if(shaft<=0) return;
    if(radius<54) {
        portico_shaft(portico.shaft[0],G.uv,G.texture+G.used,shaft);
    } else {
        stretch(x,shaft,divide(3*4608+(radius>>1),radius),104);
        gather(G.marble[0],128,0,192,shaft,32);
    }
    while(y<floor && y<224) {
        u16 flip=((y-cap)&32) ? 0x1000 : 0;
        s16 pos=y>floor-28?floor-28:y;
        mirror_strip(x+AXIS,pos,shaft,4,flip|(GATE+(G.used>>5)));
        y+=32;
    }
    G.used+=128*shaft;
}

/* Project the threshold and inner arch onto the map. All tile-sized
   steps stay behind the moving stones. The physical ink in the city's
   tiles is opaque, so the one-pixel terrain interlace disappears. */
static u16 opening(u16 radius,s16 cap,s16 floor)
{
    u16 span=divide(4*radius+1,3);
    u16 width=minimum(22,(span+4)>>3);
    s16 spring=cap-divide(4*radius,18);
    u16 bottom=minimum(28,(floor+4)>>3);
    s16 dy=span;
    /* Circle residual at x=4, y=span. Moving one tile outward
       subtracts the odd difference of the two squared abscissae.
       Move up by individual pixels until back inside the arch. */
    s16 rem=-16,delta=128;
    if(floor<232) {
        for(u16 i=0;i<width;i+=4) {
            u16 n=minimum(4,width-i);
            stone(AXIS+8*i,floor-8,SILL,0x100|((n-1)<<10));
            stone(AXIS-8*(i+n),floor-8,SILL|0x800,0x100|((n-1)<<10));
        }
    }
    for(u16 i=0;i<width;i++) {
        u16 top=0;
        if(spring>0) {
            while(rem<0 && dy>0) {
                rem+=2*dy-1;
                dy--;
            }
            if(spring>dy) top=(spring-dy+4)>>3;
            rem-=delta;
            delta+=128;
        }
        if(G.top[i]==top && G.bottom[i]==bottom) continue;
        G.top[i]=top;
        G.bottom[i]=bottom;
        u16 a=21-i,b=22+i;
        u16 addr=PLANE_A+128*top;
        u16 len=(bottom-top)*2;
        vram_step(addr+2*a,G.column[a]+top,len,128);
        vram_step(addr+2*b,G.column[b]+top,len,128);
    }
    return width;
}

static void masonry(u16 col,u16 n)
{
    vram(32+col*896,temple_data.city[col],n*896);
}

static void expand(u16 visible)
{
    u16 left=G.left>visible?G.left:visible;
    u16 right=G.right>visible?G.right:visible;
    /* Each new 28-tile city column covers 1 or 2 old 18-tile lanes.
       Do not displace a lane before its last step is inside the arch.
       The right can stream farther ahead, useful when PAL skips a tick. */
    while(left+right<G.left+G.right+3) {
        u16 west=left<22 && 22-divide((21-left)*28,18)<=visible;
        if(west && left<=right) left++;
        /* The last terrain column also serves x=40 at the scrolled edge. */
        else if(right<22 && divide((22+right)*28+27-872,18)<=visible) right++;
        else if(west) left++;
        else break;
    }
    if(left>G.left) {
        masonry(22-left,left-G.left);
        G.left=left;
    }
    if(right>G.right) {
        masonry(22+G.right,right-G.right);
        G.right=right;
    }
}

static void remnants(u16 t,u16 phase)
{
    /* Carry the silt and fans into the close-up. Low priority arches
       fall behind the city as it comes into view. */
    Picture *p=&G.old;
    if(phase<5) {
        breathe(p,t,G.yaw,-2-(G.yaw&3));
        if(phase) for(u16 i=0;i<10;i++) {
            s16 v=p->lines[0][i];
            v+=((-6-v)*phase*3)>>4;
            p->lines[0][i]=v;
            p->lines[1][i]=v+2;
        }
        show(p,t);
        static const u16 rails[4][4]={
            {0x42a,0x86e,0xac8,0xcee},
            {0x64a,0x88e,0xaca,0xcee},
            {0x86a,0xaae,0xcec,0xeee},
            {0xa8a,0xcce,0xcee,0xeee}
        };
        if(phase) cram(24,rails[phase-1],8);
        return;
    }
    trench_pan(p,trench_swell+(t&255),-6,-6,t,G.yaw,(pulse(t)&15)>>2);
    if(t<728) {
        for(u16 i=24;i<48;i++) p->sat[i].pattern|=0x6000;
        for(u16 i=20;i<24;i++) p->sat[i].pattern&=0xdfff;
        vram(SAT,p->sat,sizeof p->sat);
    } else {
        if(t<736) cram(0,G.fade[(t-728)>>1],64);
        else if(t<738) cram(0,temple_data.palette,64);
        if(t>=742 && t<744) cram(64,temple_data.palette+32,32);
        memcpy(G.sat,p->sat,128);
        u16 last=G.n;
        u16 next=0;
        if(G.n<=56 && G.open<12) {
            u16 dx=t<742?2*t+129+4*(t-724):160;
            column(G.sat+58,86-((dx&255)>>1),218-(wave(dx)>>3),2);
            next=56;
            last=78;
        }
        G.sat[G.n-1].shape=(G.sat[G.n-1].shape&0xff00)|next;
        vram(SAT,G.sat,last*8);
    }
    for(u16 i=0;i<10;i++) {
        s16 v=-6;
        if(i<4) v+=temple_data.waves[t&63][8*i];
        p->lines[0][i]=v;
        p->lines[1][i]=v+1;
    }
    vram_step(HSCROLL,p->lines[0],56,32);
    vram_step(HSCROLL+2,p->lines[1],56,32);
    if(t<744) cram(96,trench_pal+32*(17*8+(pulse(t)>>5))+16,32);
    else {
        static const u16 gleam[7]={0xeca,0xeec,0xeee,0x62a,0x88e,0xace,0xeee};
        cram(96,portico.tunnel[minimum(t-744,7)],32);
        u16 hit=pulse(t);
        if(hit>=0x90 || (hit&15)>=9) cram(114,gleam,14);
    }
}

static __attribute__((noinline)) void enter(u16 t)
{
    if(t>=764 && G.late>=3) {
        temple_approach(t,G.late==3);
        G.late=4;
        return;
    }
    u16 phase=G.age++;
    G.n=16;
    G.used=0;
    if(phase>0 && phase<=5) tessellate(phase);
    if(!phase) {
        /* The left half already occupies slots 1..360. Move the
           right into 873..1232, opening a gap for the first 18
           columns of the new city. The last step of the old flight
           stays on screen as the layers pass in front of it. */
        for(u16 k=0;k<2;k++)
            vram_step(873*32+2*k,SEA.render[0].pixels[k]+20*72,2880,8);
        for(u16 x=0;x<44;x++) for(u16 y=0;y<28;y++)
            G.column[x][y]=temple_data.map[y][x];
        decorate(G.old.sat);
        G.open=G.late=0;
        memset(G.sat,0,sizeof G.sat);
        memset(G.top,0,sizeof G.top);
        memset(G.bottom,0,sizeof G.bottom);
    } else if(phase==1) {
        memcpy(G.map,trench_page0,sizeof G.map);
        for(u16 y=10;y<28;y++) for(u16 x=20;x<48;x+=2)
            *(u32 *)(G.map[y]+x)+=0x02000200;
        vram(PLANE_A+10*128,G.map[10],18*128);
    } else if(phase==2) {
        masonry(19,6);
        for(u16 j=0;j<32;j++) {
            u16 c=temple_data.palette[j];
            u16 fog=MD_RGB(2,7,7);
            for(u16 i=0;i<4;i++) {
                fog=(fog+c)>>1&0xeee;
                G.fade[i][j]=fog;
            }
        }
    } else if(phase==3) {
        masonry(13,6);
    } else if(phase==4) {
        masonry(25,6);
        G.left=G.right=9;
        for(u16 i=0;i<22;i++) {
            Sprite *d=G.sat+56+i;
            *d=G.old.sat[i<4?i+20:i+26];
            if(i<2) d->y=0;
            d->pattern=i<4?d->pattern&0xdfff:d->pattern|0x6000;
            d->shape=(d->shape&0xff00)|(i==21?0:i+57);
        }
    } else if(phase==5) {
        for(u16 y=0;y<28;y++) for(u16 x=0;x<48;x+=2)
            *(u32 *)(G.map[y]+x)|=0x60006000;
        vram(PLANE_A,G.map,28*128);
        cram(64,trench_sea+32*17+16,32);
        reg(7,54);
        vram(SILL*32,portico.sill,sizeof portico.sill);
    } else if(t>=728) {
        s16 z=t-728;
        u16 r=18+(z*z>>3);
        s16 cap=89-2*(r-18);
        s16 floor=120+3*(r-18);
        G.open=opening(r,cap,floor);
        if(floor>=224) expand(G.open);
        vault(r,cap,floor);
        if(G.used) vram(GATE*32,G.texture,G.used);
    }
    remnants(t,phase);
    if(t>=761 && G.late<3) {
        if(!G.late) {
            vram(PLANE_B,temple_data.map,4096);
            reg(2,0x38);
            reg(4,7);
        } else if(G.late==1) {
            vram(0xd000,temple_data.fan,4096);
            temple_bend();
        }
        else temple_prepare();
        G.late++;
    }
}
