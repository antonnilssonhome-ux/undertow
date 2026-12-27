    .include "daybreak.inc"
    .text
    .globl day_project

/* Each map word describes a pair of independently sampled texels. The
   two maps are threaded together one projected scan at a time. */
day_project:
    movea.l 4(sp),a0
    movem.l d2-d7/a2-a6,-(sp)
    movem.l (a0),a2-a4
    move.w 16(a0),d6
    move.w 18(a0),d7
    move.w 20(a0),d5
    lea 12(a0),a5
    lea day_hi+32768,a0
    lea day_lo+32768,a1
    lea 8(a4),a6
1:
    /* Keep the remaining strip count above the output word. */
    swap d5
    /* Reciprocal depth times two basis vectors. */
    move.w (a4)+,d1
    move.w d1,d0
    muls.w d6,d1
    muls.w d7,d0
    moveq #0,d4
    move.w #0x8000,d4
    add.l d4,d1
    add.l d4,d0
    swap d1
    swap d0
    move.w d1,d3
    move.w d3,d2
    add.w d0,d2
    /* The centre is forty texels in from the left. Shift the two
       basis sums by 5 * 8 in wrapping 8.8 texture coordinates. */
    neg.w d2
    move.w d2,d4
    lsl.w #2,d2
    add.w d4,d2
    lsl.w #3,d2
    add.w (a5),d2
    move.w d3,d4
    sub.w d0,d4
    move.w d4,d5
    lsl.w #2,d4
    add.w d5,d4
    lsl.w #3,d4
    add.w 2(a5),d4

    /* d0 and d1 carry U's fractional part above a full 8.8 V. ADDX
       steps U's remaining integer byte and wraps at the texture edge. */
    move.w d0,d5
    move.w d2,d0
    lsl.w #8,d0
    swap d0
    move.w d4,d0
    lsl.w #8,d1
    swap d1
    move.w d5,d1
    lsr.w #8,d2
    lsr.w #8,d3
    move.w #0x8100,d5
    cmpa.l a6,a4
    bhi.s 2f
    move.w #0xa100,d5
2:
    .rept 40
    move.w d0,d4
    move.b d2,d4
    move.b (a0,d4.w),d5
    add.l d1,d0
    addx.b d3,d2
    move.w d0,d4
    move.b d2,d4
    or.b (a1,d4.w),d5
    move.w d5,(a2)+
    add.l d1,d0
    addx.b d3,d2
    .endr
    lea 48(a2),a2
    exg a2,a3
    swap d5
    dbra d5,1b
    movem.l (sp)+,d2-d7/a2-a6
    rts

    .globl day_shimmer
day_shimmer:
    movea.l 4(sp),a0
    move.w 10(sp),d0        /* waterline */
    move.w 14(sp),d1        /* solar reflection, left edge */
    movem.l d2-d4/a2-a3,-(sp)
    move.w 38(sp),d2        /* time */
    move.w d2,d4
    lea day_roll,a3
    add.w d2,d2
    move.w d2,d3
    andi.w #510,d3
    lea (a3,d3.w),a1
    move.w d2,d3
    add.w d2,d3
    add.w d3,d2
    andi.w #510,d3
    lea (a3,d3.w),a2
    andi.w #510,d2
    lea (a3,d2.w),a3
    .set glint,0
    .rept 12
    move.w ((glint*106)&510)(a3),d2
    add.w ((glint*(-142))&510)(a2),d2
    add.w d1,d2
    move.w d0,(a0)+
    move.w #(0xc00+11+glint*2),(a0)+
    move.w #(0xe000+122+4*glint),(a0)+
    move.w d2,(a0)+
    addi.w #32,d2
    move.w d0,(a0)+
    move.w #(0xc00+12+glint*2),(a0)+
    move.w #(0xe800+122+4*glint),(a0)+
    move.w d2,(a0)+
    addq.w #8,d0
    .set glint,glint+1
    .endr
    move.w 42(sp),d2        /* accent phase */
    neg.w d4
    /* Shifting the phase into a word offset also yields a carry when
       the solo is using the first six motes. Their links stay fixed. */
    add.w d2,d2
    lea 1f(pc),a2
    adda.w d2,a2
    bcc.s .Lall_motes
    lea 48(a0),a0
    addi.b #96,d4
    bra.w .Lsky_motes
.Lall_motes:
    .set mote,0
    .rept 16
    .if mote==6
.Lsky_motes:
    .endif
    moveq #0,d0
    move.b d4,d0
    addi.w #128,d0
    move.w d0,(a0)+
    move.w #(35+mote),(a0)+
    move.w (mote*2)(a2),(a0)+
    move.w (mote*22)(a1),d2
    addi.w #(139+((mote*97)%286)),d2
    move.w d2,(a0)+
    addi.b #16,d4
    .set mote,mote+1
    .endr
    movem.l (sp)+,d2-d4/a2-a3
    rts
1:
    .rept 5
    .word 0x80aa,0x80ab,0x80ac,0x80ad
    .endr
