/* UNDERTOW. Expand each 8x8 pattern as two pairs of 4x4 codewords.
   A ROM offset fits a signed 68000 index. The VDP handles the larger
   vectors, their flips and the four local colour maps. */
    .section .rodata.film,"a"
    .balign 4
    .globl film_data
film_data:
#if LINK_MEDUSA
#define FILM "exposure.vq"
#else
#define FILM "demo/assets/medusa.vq"
#endif
#if LINK_BLOOM
#include "reel.h"
    .incbin FILM,0,FILM_END
    .balign 4
filament_lut:
    .incbin "filament.lut"
#else
    .incbin FILM
#endif

    .balign 2
    .globl closeup_ink
closeup_ink:
    .incbin "demo/assets/closeup.pal"

#if LINK_BLOOM
    .section .text.filament,"ax"
    .globl film_strip
/* Gather the two rows of four cells under a 32 x 16 window. Decode
   both flip flags, both pattern sources and all eight intensity banks.
   The result is a transparent sprite in the VDP's column order. */
film_strip:
    movea.l 4(sp),a0
    movea.l 12(sp),a1
    movem.l d2-d5/a2-a6,-(sp)
    movea.l 44(sp),a2
    adda.l #32768,a2
    lea film_data+96,a3
    lea filament_lut,a6
    moveq #7,d5
    moveq #0,d2
1:  move.w (a0),d1
    move.w d1,d0
    andi.w #2047,d0
    lsl.w #5,d0
    movea.l a3,a5
    bpl.s 2f
    movea.l a2,a5
2:  adda.w d0,a5
    move.w d1,d0
    lsr.w #5,d0
    andi.w #0x700,d0
    btst #11,d1
    beq.s 3f
    ori.w #0x800,d0
3:  lea (a6,d0.w),a4
    moveq #4,d3
    btst #12,d1
    beq.s 4f
    lea 28(a5),a5
    neg.w d3
4:  btst #11,d1
    bne.w 5f
    subq.w #4,d3
    .rept 8
    .rept 4
    move.b (a5)+,d2
    move.b (a4,d2.w),(a1)+
    .endr
    adda.w d3,a5
    .endr
    bra.w 6f
5:  addq.w #4,d3
    addq.l #4,a5
    .rept 8
    .rept 4
    move.b -(a5),d2
    move.b (a4,d2.w),(a1)+
    .endr
    adda.w d3,a5
    .endr
6:  lea 128(a0),a0
    btst #0,d5
    bne.s 7f
    lea -254(a0),a0
7:  dbra d5,1b
    movem.l (sp)+,d2-d5/a2-a6
    rts
#endif

    .section .text.film,"ax"
    .globl film_detail
film_detail:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    move.w 14(sp),d0
    movem.l d2-d3/a2-a4,-(sp)
    lea film_data+128+1023*32,a2
    bra 2f
1:  move.w (a0)+,d1
    move.w (a0)+,d2
    move.w d1,d3
    lsr.w #1,d3
    andi.w #0x7ff8,d3
    lea (a2,d3.w),a3
    move.w d2,d3
    lsr.w #1,d3
    andi.w #0x7ff8,d3
    lea (a2,d3.w),a4
    .rept 4
    move.w (a3)+,(a1)+
    move.w (a4)+,(a1)+
    .endr
    lsl.w #8,d1
    move.b (a0)+,d1
    lsl.w #3,d1
    andi.w #0x7ff8,d1
    lea (a2,d1.w),a3
    lsl.w #8,d2
    move.b (a0)+,d2
    lsl.w #3,d2
    andi.w #0x7ff8,d2
    lea (a2,d2.w),a4
    .rept 4
    move.w (a3)+,(a1)+
    move.w (a4)+,(a1)+
    .endr
2:  dbra d0,1b
    movem.l (sp)+,d2-d3/a2-a4
    rts

    .globl film_map
#if LINK_MEDUSA
    .globl film_line
film_line:
    moveq #0,d0
    bra.s film_decode
#endif
film_map:
    moveq #27,d0
film_decode:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    movem.l d2-d3/a2-a4,-(sp)
    move.w 34(sp),d3
    movea.l 36(sp),a4
    lea film_data+128+1023*32+32768,a3
    move.w d0,d2
    moveq #0,d1
1:  lea 80(a1),a2
2:  move.b (a0)+,d1
    bmi.s 3f
    add.w d1,d1
    move.w (a3,d1.w),(a1)+
5:  cmpa.l a2,a1
    bcs.s 2b
    lea 48(a1),a1
    dbra d2,1b
    movem.l (sp)+,d2-d3/a2-a4
    rts
3:  cmpi.b #144,d1
    bhs.s 6f
    move.w d1,d0
    ror.w #3,d0
    andi.w #0xe000,d0
    or.w d3,d0
    move.w d0,(a1)+
    addq.w #1,d3
    bra.s 5b
6:  cmpi.b #192,d1
    bhs.s 8f
    subi.w #144,d1
    move.w (a4)+,d0
7:  move.w d0,(a1)+
    dbra d1,7b
    moveq #0,d1
    bra.s 5b
8:  andi.w #63,d1
9:  move.w (a4)+,(a1)+
    dbra d1,9b
    moveq #0,d1
    bra.s 5b
