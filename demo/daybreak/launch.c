#if LINK_CODA
/* Keep looking up through Daybreak's night sky as the planet enters.
   The front 12 KiB belong to either camera's normal working buffers. */
#include "fx/fx.h"
#include "daybreak_table.h"

enum { CLOUD=847, FOLD=1036, WIDTH=42, HEIGHT=41 };
typedef struct { u32 data[8]; } Tile;
typedef struct {
    u16 sky[32][64], stars[32][64], alias[896];
    Tile bank[FOLD-CLOUD];
    u16 next, transfer, offset[2];
} Fold;
typedef struct { s16 x,y,span; } Track;
typedef struct {
    u16 x[40], y[40], palette[64];
    Tile image[21];
    Track wake[16];
    u16 head;
} Rider;
typedef struct {
    union { Fold fold; Rider rider; };
    u8 wing[9][HEIGHT][WIDTH];
} Launch;
_Static_assert(12288+sizeof(Launch)<=sizeof work,"orbital launch scratch");
#define L (*(Launch *)(work+12288))

extern void coda_load(u16 stage);
extern void orbit_scale(void *to,const void *source,const void *coords,u16 columns);

/* Expand the existing articulated sprites into a half-wing sampler.
   Column 40 and row 40 are transparent guards for rounded tile edges. */
static void unpack(u8 *p,const u8 *src)
{
    for(u16 y=0;y<8;y++,p+=WIDTH-8) {
        for(u16 x=0;x<4;x++) {
            u8 pair=*src++;
            *p++=pair>>4;
            *p++=pair&15;
        }
    }
}

static void sail(u16 pose)
{
    u8 (*sheet)[WIDTH]=L.wing[pose];
    memset(sheet,0,HEIGHT*WIDTH);
    const u8 *in=day_sprites+pose*384;
    for(u16 x=0;x<4;x++) {
        for(u16 y=0;y<3;y++,in+=32)
            unpack(&sheet[4+y*8][6+x*8],in);
    }
    for(u16 y=0;y<32;y++) {
        const u8 *row=day_sprites+112*32+y*4;
        for(u16 x=0;x<8;x++) {
            u16 ink=x&1?row[x>>1]&15:row[x>>1]>>4;
            if(ink) sheet[y][x]=ink;
        }
    }
    for(u16 y=28;y<40;y++) sheet[y][0]=y==39?13:4;
}

/* Put the visible 32 rows into half of each 64-row map. Fold the
   remaining cloud patterns into the space later used for lettering.
   Preserve any patterns here that are still visible during the copy. */
static void prepare(u16 step)
{
    Fold *f=&L.fold;
    const Tile *art=(const Tile *)day_cloud;
    if(!step) {
        f->next=CLOUD;
        f->transfer=0;
        memset(f->alias,0,sizeof f->alias);
    } else if(step<10) {
        u16 j=step-1;
        sail(j);
        memcpy(f->bank+j*21,art+CLOUD-512+j*21,21*32);
        for(u16 y=j*4;y<j*4+4 && y<34;y++)
            for(u16 x=12;x<55;x++) {
                u16 k=day_sky[y*64+x]&2047;
                if(k>=CLOUD && k<FOLD) f->alias[k-512]=k;
            }
    } else if(step<26) {
        for(u16 y=2*(step-10);y<2*(step-9);y++) {
            for(u16 x=0;x<43;x++) {
                u16 cell=day_sky[y*64+x+12];
                u16 k=(cell&2047)-512;
                u16 v=f->alias[k];
                if(!v) {
                    while(f->alias[f->next-512]) f->next++;
                    v=f->alias[k]=f->next++;
                    f->bank[v-CLOUD]=art[k];
                }
                f->sky[y][x]=(cell&0xf800)|v;
            }
            memset(&f->sky[y][43],0,42);
            for(u16 x=0;x<64;x++) {
                u16 v=day_stars[y*64+((x+47)&63)];
                f->stars[y][x]=v?v+2:0;
            }
        }
    }
}

/* There is no map switch while a row is crossing the bottom edge.
   The sky is first resident twice. A change to VSRAM then frees the
   upper halves of both maps for the planet and its inclined rings. */
void orbit_climb(u16 step,u16 t,u16 top)
{
    Fold *f=&L.fold;
    if(step<26) prepare(step);
    if(t<748) return;
    u16 n=f->transfer++;
    if(!n) vram(CLOUD*32,f->bank,96*32);
    else if(n==1) vram((CLOUD+96)*32,f->bank+96,sizeof f->bank-96*32);
    else if(n==2) vram(0xd000,f->stars,4096);
    else if(n==3) vram(0xf000,f->sky,4096);
    else {
        static const s16 pan[]={-8,-8};
        if(n==4) {
            reg(11,0);
            vram(172*32,day_sprites+169*32,128);
        }
        f->offset[0]=f->offset[1]=256+top;
        vsram(0,f->offset,4);
        vram(0xbc00,pan,4);
        coda_load(n-4);
    }
}

void orbit_cold(void)
{
    for(u16 k=0;k<26;k++) prepare(k);
    vram(CLOUD*32,L.fold.bank,sizeof L.fold.bank);
    vram(0xd000,L.fold.stars,4096);
    vram(0xf000,L.fold.sky,4096);
    vram(172*32,day_sprites+169*32,128);
}

/* During the first half-bar the sphere is still above the picture.
   Its idle sampling time goes to the largest views of the glider.
   A mirrored pair and two tip extensions cover up to eighty pixels. */
u16 orbit_rider(Sprite *s,u16 t,u16 phase,s16 cx,s16 cy,const u16 *sky,u16 flare)
{
    Rider *r=&L.rider;
    s16 c=cosine(phase),a=wave(phase);
    s16 x=cx+46-mul8(c+256,7)+mul8(mul8(wave(phase*2),a),70);
    s16 y=cy-36+mul8(c+256,8)+mul8(a,64);
    u16 n=0;
    if(t<=32 && !(t&1)) {
        const u16 *initial=day_palette+32*256;
        for(u16 i=0;i<64;i++) {
            u16 old=initial[i],next=sky[i];
            u16 rb=product(old&0xe0e,16-(t>>1))+product(next&0xe0e,t>>1)+0x1010;
            u16 g=product(old&0xe0,16-(t>>1))+product(next&0xe0,t>>1)+0x100;
            r->palette[i]=((rb>>4)&0xe0e)|((g>>4)&0xe0);
        }
        cram(0,r->palette,128);
    }
    u16 radius=1+div_u(product(96-t,96-t)*39,9216);
    s16 bend=cosine(t*3)>>6;
    if(t<72) {
        u16 columns=(radius+7)>>3;
        u16 wide=lo(columns,4);
        u16 step=div_u(40*256,radius);
        u16 cursor=step>>1;
        for(u16 i=0;i<columns*8;i++,cursor+=step) {
            u16 p=i<radius?cursor>>8:40;
            r->x[i]=p;
            r->y[i]=p*WIDTH;
        }
        orbit_scale(r->image,L.wing[4+bend],r,columns);
        vram(FOLD*32,r->image,(wide*columns+(columns==5))*32);
        s16 top=y-((product(radius,102)+128)>>8);
        u16 shape=SHAPE(wide,wide);
        spr(s,n++,x,top,HI|FOLD,shape);
        spr(s,n++,x-wide*8,top,HI|HF|FOLD,shape);
        if(columns==5) {
            spr(s,n++,x+32,top,HI|(FOLD+16),SHAPE(1,4));
            spr(s,n++,x-40,top,HI|HF|(FOLD+16),SHAPE(1,4));
            spr(s,n++,x,top+32,HI|(FOLD+20),0);
            spr(s,n++,x-8,top+32,HI|HF|(FOLD+20),0);
        }
    }
    if(t>=60) {
        u16 glow=lo(7,1+((t-60)>>2));
        spr(s,n++,x-8,y-8,HI|P2|(flare+4*glow),SHAPE(2,2));
    }
    /* A bell answers the keys from the other side every twelve ticks.
       The wingtip sparks take turns. Their old positions draw the wake. */
    if(!t) r->head=0;
    u16 j=r->head++;
    s16 span=mul8(radius,238);
    s16 tip=y+mul8(bend*13,radius);
    Track *wing=&r->wake[j&15];
    wing->x=x;
    wing->y=tip;
    wing->span=span;
    if(t<60) {
        u16 chime=div_u(t,12);
        u16 age=t-12*chime;
        spr(s,n++,x+(chime&1?-span:span)-8,tip-8,
            HI|P2|(flare+4*(6-(age>>1))),SHAPE(2,2));
    }
    for(u16 i=3;i<16 && i<=j;i+=4) {
        const Track *a=&r->wake[(j-i)&15];
        u16 cell=HI|(174-lo(i>>2,2));
        spr(s,n++,a->x+a->span-4,a->y-4,cell,0);
        if(t<72) spr(s,n++,a->x-a->span-4,a->y-4,cell,0);
    }
    return n;
}
#endif
