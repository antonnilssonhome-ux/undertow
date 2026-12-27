/* Polar ring ray caster for concentric sprite patterns.
   One incoming ray in every byte, two outgoing directions per
   discriminant because p is odd and q is even in delta-azimuth. */
#include "optics_data.h"
    .include "optics.inc"
    .include "optic_project.inc"

    .text
    .macro cast name, step, cols, stride, square
    .globl \name
\name:
    movem.l d2-d7/a2-a6,-(sp)
    movea.l 48(sp),a0
    movea.l (a0)+,a1           /* first destination centre */
    movea.l (a0)+,a6           /* L*sin(alpha-theta) */
    movea.l (a0)+,a3           /* scaled -cos(theta) */
    move.l (a0)+,d6            /* d*(1-cos(phi)), T^2-p^2 */
    movea.l (a0)+,a5           /* material */
    move.w 4(a0),d7            /* rings minus 1 */
    move.w 6(a0),d4            /* 0 halfway between columns, 1 on a column */
    lea \square+510,a4
    move.l a4,d5
    movea.l a1,a0
1:
    move.w (a6),d2
    add.w -(2+2*OPT_Q_BINS)(a3),d2
    lea -2*\step(a6),a6
    move.l a0,d3
    movea.l d5,a4
    adda.w d2,a4
    movea.l d6,a2
    lea (a0,d4.w),a1
    move.w (a2)+,d1
    sub.w (a4),d1             /* First delta at centre rounds to zero. */
    bls.s 5f
2:
    /* Test the live half-chord against the return cone. A borrow
       selects the third-hit material at a negative displacement. */
    moveq #(2*OPT_Q_BINS-2),d2
    and.w d1,d2
    move.w -(2*OPT_Q_BINS)(a3,d2.w),d2
    sub.w d1,d2
    bcc.s 4f
    move.w d2,d1
4:
    move.b (a5,d1.w),d0
    move.b d0,(a0)+
    move.b d0,-(a1)
    move.w (a2)+,d1
    move.w (a3,d1.w),d2        /* q - q0 */
    move.w (a2)+,d1            /* T^2 - p^2 */
    sub.w (a4,d2.w),d1         /* subtract q^2. The remainder is */
    bhi.s 2b
5:
    movea.l d3,a0
    lea \cols(a0),a0
    lea \stride(a3),a3
    dbra d7,1b
    movem.l (sp)+,d2-d7/a2-a6
    rts
    .endm
    cast optic_cast_moon,MOON_STEP,MOON_COLS,MOON_STRIDE,moon_square
    cast optic_cast_orb,ORB_STEP,ORB_COLS,ORB_STRIDE,orb_square

    /* Restore only the cone touched by each cast. Two guard rings are
       sufficient at either pole, even for an aperture on the meridian. */
    .macro undo name, cols
    .globl \name
\name:
    movem.l d2-d7/a2,-(sp)
    movea.l 32(sp),a0
    move.w 24(a0),d7
    move.l 20(a0),d0
    andi.b #254,d0
    movea.l d0,a1
    move.l (a0),d0
    andi.b #254,d0
    movea.l d0,a0
1:  movem.l -16(a1),d0-d6/a2
    movem.l d0-d6/a2,-16(a0)
    lea \cols(a0),a0
    lea \cols(a1),a1
    dbra d7,1b
    movem.l (sp)+,d2-d7/a2
    rts
    .endm
    undo optic_clear_moon,MOON_COLS
    undo optic_clear_orb,ORB_COLS

    /* Plane A's skyline stays rigid. Plane B moves at its own rate with
       refraction above the horizon, then turns into the mirrored floor. */
    .globl optic_tide
optic_tide:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    move.w 14(sp),d0
    move.w 18(sp),d1
    movem.l d2-d3,-(sp)
    move.w d0,d2
    swap d2
    .rept 168
    move.w (a1)+,d2
    add.w d1,d2
    move.l d2,(a0)+
    .endr
    move.w 30(sp),d2
    move.w 34(sp),d3
    move.w d2,d0
    move.w d3,d1
    asr.w #8,d0
    asr.w #8,d1
    lsl.w #8,d2
    lsl.w #8,d3
    .rept 56
    move.w d0,(a0)+
    move.w d0,(a0)+
    add.w d3,d2
    addx.w d1,d0
    .endr
    movem.l (sp)+,d2-d3
    rts

    /* A 32x32 hardware sprite per block. The eight patterns along the
       bottom edge of the large mirror and the four on each satellite
       serve again in the water, upside down in the dim sea palette. */
    .macro body nx,ny,xp,yp,tile,flip=0
    move.w \yp(a1),d0
    move.w \xp(a1),d5
    addi.w #(128-16*\nx),d5
    move.w d7,d2
    addi.w #\tile,d2
    .if \flip
    move.w #(336-16*\nx),d1
    sub.w d0,d1
    addi.w #(16*\nx+1),d0
    cmp.w d0,d1
    ble.s 1f
    move.w d1,d0
1:  addi.w #128,d0
    add.w d6,d5
    .else
    addi.w #(128-16*\nx),d0
    .endif
    .rept \ny
    move.w d5,d1
    .rept \nx
    move.w d0,(a0)+
    move.w d3,(a0)+
    move.w d2,(a0)+
    move.w d1,(a0)+
    addq.w #1,d3
    addi.w #16,d2
    addi.w #32,d1
    .endr
    addi.w #32,d0
    .if \flip
    subi.w #(32*\nx),d2
    sub.w d6,d5
    sub.w d6,d5
    .endif
    .endr
    .endm

    .globl optic_bodies
optic_bodies:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    movem.l d2-d3/d5-d7,-(sp)
    move.w 34(sp),d7
    move.w 38(sp),d6
    move.w #0xf04,d3
    cmpi.w #320,8(a1)
    bhs 1f
    body 2,2,12,14,0xe100
1:  cmpi.w #320,18(a1)
    bhs 2f
    body 2,2,22,24,0xa140
2:  body 4,4,0,2,0xc000
    cmpi.w #320,8(a1)
    blo 3f
    body 2,2,12,14,0xe100
3:  cmpi.w #320,18(a1)
    blo 4f
    body 2,2,22,24,0xa140
4:  body 4,2,0,2,0x10c0,1
    body 2,2,12,14,0x1120,1
    body 2,2,22,24,0x1160,1
    movem.l (sp)+,d2-d3/d5-d7
    rts

    /* Each mote owns its own 10-line band. Even at an eclipse the three
       highlights and a mote together need only 40 of the 64 spare dots. */
    .globl optic_dust
optic_dust:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    move.w 14(sp),d0
    move.w 18(sp),d1
    movem.l d2-d4,-(sp)
    move.w 34(sp),d2
    andi.w #255,d0
    .set mote,0
    .rept 24
    move.w d0,d3
    addi.w #128,d3
    move.w d3,(a0)+
    .if mote==23
    move.w #0,(a0)+
    .else
    move.w #(44+mote),(a0)+
    .endif
    move.w d1,d4
    andi.w #7,d4
    or.w d2,d4
    move.w d4,(a0)+
    move.w ((mote*74)&510)(a1),d4
    addi.w #(148+((mote*107+51)%280)),d4
    move.w d4,(a0)+
    addi.b #10,d0
    addq.w #5,d1
    .set mote,mote+1
    .endr
    movem.l (sp)+,d2-d4
    rts
