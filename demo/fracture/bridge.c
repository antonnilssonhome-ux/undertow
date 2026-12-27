/* The broken mirror becomes a shutter with the display still enabled. */
#if LINK_FRACTURE
#include "bridge.h"
#include "rim.h"
#include "fracture_data.h"
#include "optics_data.h"

/* The face has 980 tiles including the sprites. The engraving takes the
   remaining low slots plus 90 tiles at D000. Its only tile shared with
   the face is 207. The sky occupies 1073..1450 and shares 867 with
   the coast. The last 32 coast tiles moved to 1451 for the Bloom cut. */
_Static_assert(FR_LENS==1002 && FR_OLD==1152 && sizeof fr_tiles==1091*32,
               "check the overlap between the coast, engraving and sky");
enum { SKY=1073, UPPER=1488, LOWER=1984 };

static void plates(u16 first,u16 count)
{
    vram(first*32,fr_tiles+(first-1)*16,count*32);
}

/* The retiring coast still needs 981..1001. Mount the corresponding
   pieces of the shutter alongside its regular tiles in the window area.
   The blade cells stay transparent until the mechanism is ready. */
static void engrave(u16 block)
{
    u16 *map=(u16 *)work+block*256;
    const u16 *src=fr_marks+block*256;
    for (u16 i=0;i<256;i++) {
        u16 cell=*src++;
        if (cell<0xe000) cell=0x8000;
        else {
            u16 tile=cell&2047;
            if (tile==207) cell+=1775-207;
            else if (tile<1664) cell+=1754-981;
        }
        *map++=cell;
    }
}

/* One additional burst at most per field. The PAL clock sometimes
   advances by two ticks, so each phase has an earliest start time. */
static void load(u16 k,u16 base)
{
    u16 n=RELAY.phase;
    switch(n) {
    case 0:
        /* These six pieces remain visible across the bar line.
           The last eight tiles of VRAM stay available for the dust. */
        vram(UPPER*32,RELAY.texture+4*512,1536);
        vram(LOWER*32,RELAY.texture+8*512,1536);
        break;
    case 1: case 2: case 3:
        plates(386-base+(n-1)*128,128);
        break;
    case 4:
        vram(1664*32,fr_tiles+1001*16,90*32);
        vram(1754*32,fr_tiles+980*16,21*32);
        vram(1775*32,fr_tiles+206*16,32);
        break;
    case 5:
        if (k<18 || RELAY.etch<8) return;
        vram(PLANE_A,work,sizeof fr_marks);
        break;
    case 6: plates(769,98); break;
    case 7: plates(868,112); break;
    case 8:
        plates(980,22);
        vram_clear(FR_LENS*32,(SKY-FR_LENS)*32);
        break;
    /* Each group of eight shards releases another 128 tiles once the
       last member has either flown off screen or moved to high VRAM. */
    case 9:
        if (k<31) return;
        reg(11,7);
        plates(base+256,128);
        break;
    case 10:
        if (k<36) return;
        plates(base+128,128);
        break;
    case 11:
        if (k<39) return;
        plates(base,128);
        break;
    case 12:
        if (k<41) return;
        plates(867,1);
        vram(PLANE_B,fr_face,sizeof fr_face);
        break;
    case 13:
        vram_clear(SKY*32,(FR_OLD-SKY)*32);
        break;
    case 14:
        if (k<44) return;
        vram(PLANE_A,fr_marks,sizeof fr_marks);
        break;
    default: return;
    }
    RELAY.phase=n+1;
}

/* Raise the middle of the horizon and bleed away its cyan. The second
   eye palette grows out of the first as the scroll error settles. */
static void dissolve(s16 k)
{
    s16 *vs=RELAY.trough;
    s16 settle=k<46 ? 46-k : 0;
    for (s16 i=0;i<20;i++) {
        s16 near=cosine(13*i-123);
        s16 shape=k<=40 ? (near+256)*(k-30)>>7 : wave(i*7+k*19)*settle>>7;
        *vs++=0;
        *vs++=shape;
    }
    join_rim(RELAY.trough);
    vsram(0,RELAY.trough,80);
    if (k>=44) {
        cram(0,fr_veil,64);
        return;
    }
    s16 level=k<32 ? 0 : k<=40 ? k-32 : (k-40)*2;
    const u16 *src=k<=40 ? optic_pal+16*64 : fr_veil;
    const u16 *dst=k<=40 ? fr_veil : fr_veil+16;
    /* A whole byte separates red from blue. Both weighted sums fit
       before shifting the two channels down together. */
    for (u16 i=0;i<16;i++) {
        u16 a=*src++,b=*dst++;
        s16 rb=a&0xe0e, g=a&0xe0;
        s16 p=rb*8+((s16)(b&0xe0e)-rb)*level+0x808;
        s16 q=g*8+((s16)(b&0xe0)-g)*level+0x80;
        RELAY.sky[i]=((p>>3)&0xe0e)|((q>>3)&0xe0);
    }
    if (k<=40) cram(0,RELAY.sky,32);
    else {
        cram(0,fr_veil,32);
        cram(32,RELAY.sky,32);
    }
}

/* Pull the arcs of the bearing together on the double kick. The sky
   runs underneath until the last roll tails off into the eye. */
static void align(u16 *scroll,s16 k)
{
    s16 spread=k<24 ? (24-k)*11 : k<30 ? (30-k)*6 : k<40 ? (40-k)*2 : 0;
    s16 settle=k<46 ? 46-k : 0;
    for (u16 y=0;y<224;y+=8) {
        s16 dx=(wave(y*3+k*13)*spread)>>8;
        if (k<24) dx+=y&8 ? spread : -spread;
        s16 split=(wave(y*5+k*9)*settle)>>5;
        for (u16 i=0;i<8;i++) {
            *scroll++=dx;
            if (k>=41) *scroll=split;
            scroll++;
        }
    }
}

void fracture_fall(u16 k,u16 *scroll,OpticPiece *pieces)
{
    u16 base=1+RELAY.page*384;
    /* Reuse the texture buffer for the temporary map, then the lens.
       Clear it only after the VDP has consumed the map. */
    u16 row=RELAY.row;
    if (RELAY.phase && RELAY.etch<8) {
        engrave(RELAY.etch++);
    } else if ((RELAY.phase>=5 && row<FR_HEIGHT) ||
               (RELAY.phase>=6 && row==FR_HEIGHT)) {
        fracture_prime(row);
        RELAY.row=row+8;
    }
    load(k,base);
    OpticPiece *out=RELAY.glass;
    for (u16 i=0;i<24;i++) {
        OpticPiece *s=pieces+i;
        u16 offset=(s->pattern&2047)-base;
        if ((u16)(offset-4*16)<48) s->pattern+=UPPER-base-4*16;
        else if ((u16)(offset-8*16)<48) s->pattern+=LOWER-base-8*16;
        else continue;
        *out++=*s;
    }
    if (k>=18) align(scroll,k);
    if (k>=30) {
        cram(96,fr_lamps+((k>>1)%5)*16,32);
        dissolve(k);
    }
    if (RELAY.phase==15) {
        RELAY.tick=vtimer;
        RELAY.marker=FR_MARK;
    }
}
#endif
