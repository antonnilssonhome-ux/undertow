    .include "fracture.inc"

/* Each ring can choose any height and rotation. Build the bank of
   four wrapped source pointers once, possibly a few rows per field.
   The pitch is 40 words. A row has 32 phases, each 16 bytes.
   A different pointer crosses phase 31 every eighth increment. */
    .macro quadrant wraps
    .rept 8
    movem.l d0-d3,pos(a0)
    .set pos,pos+16
    addq.l #2,d0
    addq.l #2,d1
    addq.l #2,d2
    addq.l #2,d3
    .endr
    subi.l #64,\wraps
    .endm

    .globl fr_prepare
fr_prepare:
    movea.l 4(sp),a0
    move.l 8(sp),d0
    movem.l d2-d4,-(sp)
    move.l d0,d1
    addi.l #16,d1
    move.l d1,d2
    addi.l #16,d2
    move.l d2,d3
    addi.l #16,d3
    move.w 26(sp),d4
    subq.w #1,d4
1:  .set pos,0
    quadrant d3
    quadrant d2
    quadrant d1
    quadrant d0
    addi.l #80,d0
    addi.l #80,d1
    addi.l #80,d2
    addi.l #80,d3
    lea 512(a0),a0
    dbra d4,1b
    movem.l (sp)+,d2-d4
    rts

/* Q7.9 distance. The lookup is centred at row 40 to cover the full bank
   with one 16-bit index. Bits 4..8 hold the angular phase. The shutter,
   bearing and outer ring can move independently. */
    .globl fr_position
fr_position:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    move.w 14(sp),d1
    add.w d1,d1
    movem.l d2-d7,-(sp)
    move.w 42(sp),d2
    move.w d2,d3
    move.w d2,d4
    neg.w d4
    asr.w #1,d3
    move.w 46(sp),d5
    lsl.w #8,d5
    add.w d5,d5
    .irp r,d2,d3,d4
    andi.w #31,\r
    lsl.w #4,\r
    subi.w #40*512,\r
    .endr
    sub.w d5,d2
    moveq #0,d0
    moveq #73,d6
1:  move.w (a1)+,d7
    add.w d0,d7
    andi.w #0xfe00,d7
    cmp.w d5,d7
    bcs.s 3f
    cmpi.w #52*512,d7
    bcc.s 4f
    add.w d2,d7
2:  move.w d7,(a0)+
    add.w d1,d0
    cmpi.w #80*512,d0
    bcc.s 7f
    dbra d6,1b
    bra.s 8f
3:  move.w #39*512,d7
    bra.s 2b
4:  cmpi.w #75*512,d7
    bcc.s 3b
    cmpi.w #61*512,d7
    bcc.s 5f
    add.w d3,d7
    bra.s 2b
5:  add.w d4,d7
    bra.s 2b
6:  move.w #39*512,(a0)+
7:  dbra d6,6b
8:  movem.l (sp)+,d2-d7
    rts

/* Plane B's scroll needs only the bottom ten bits. Use the other six
   for the fractional horizontal position of plane A. B varies within
   [278,746] including the ramp, so it cannot carry into those bits.
   One add per pixel row then advances both independent gradients. */
    .macro strip base
    move.w (a1)+,d6
    muls.w d4,d6
    asr.l #8,d6
    add.l \base,d6
    add.l a5,d6
    adda.l a4,a5
    move.w (a2)+,d7
    ext.l d7
    add.l a3,d7
    .rept 7
    move.l d6,(a0)+
    add.l d7,d6
    .endr
    move.l d6,(a0)+
    .endm

    .globl fr_lines
fr_lines:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    movem.l d2-d7/a2-a5,-(sp)
    movem.l (a1),d0-d3
    movea.l 52(sp),a1
    movea.l 56(sp),a2
    move.w 62(sp),d4
    /* a3 advances one row and a4 one strip. Start 14 strips above
       the pivot and round the horizontal sample to the nearest pixel. */
    move.w 70(sp),d5
    ext.l d5
    lsl.l #8,d5
    lsl.l #2,d5
    movea.l d5,a3
    lsl.l #3,d5
    movea.l d5,a4
    lsl.l #4,d5
    neg.l d5
    add.l a4,d5
    add.l a4,d5
    addi.l #0x8000,d5
    movea.l d5,a5
    moveq #0,d7
    move.w 66(sp),d7
    swap d7
    .irp r,d0,d1,d2,d3
    add.l d7,\r
    .endr
    add.l d7,d7
    move.l d7,-(sp)
    moveq #2,d5
1:  strip d0
    strip d1
    strip d2
    strip d3
    dbra d5,1b
    strip d0
    strip d1
    /* At line 112 the displacement of the glass reverses. */
    move.l (sp)+,d7
    .irp r,d0,d1,d2,d3
    sub.l d7,\r
    .endr
    strip d2
    strip d3
    moveq #2,d5
2:  strip d0
    strip d1
    strip d2
    strip d3
    dbra d5,2b
    movem.l (sp)+,d2-d7/a2-a5
    rts
