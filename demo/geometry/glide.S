/* Two refreshes out of three show a finished picture of the ray. Slide its
   lines and columns towards the next pose in the meantime. The scroll
   tables can move every line sideways and every sixteen pixels up or down,
   which follows the turn of the hull and the beat of the wings closely.

   Each of the body's points belongs to one band of sixteen lines and one
   column of the scroll table. A band moves by the mean of its own points
   and, at half the weight, of its neighbours'. A long holds the number of
   points above their signed sum. One more point with the mean motion of
   the whole body steadies the sparse ends. */
    .include "manta_axes.inc"
    .text
    .equ GLIDE_ROWS,14
    .equ GLIDE_COLS,20
    .equ GLIDE_SUMS,4*(GLIDE_ROWS+2+GLIDE_COLS+2)

/* One band after another. A2 reads the sums, D5 holds the steady point.
   Leaves whole pixels for one third in D0 and for two thirds in D1.
   Bands far from any point take the steady one, worked out in advance. */
    .macro glide_bands count
      move.l d5,d1
      sub.w d6,d1
      muls.w 2(a4),d1
      move.l d1,d0
      add.l d6,d0
      swap d0
      movea.w d0,a0
      add.l d1,d1
      add.l d6,d1
      swap d1
      movea.w d1,a1
      move.l -4(a2),d1
      move.l (a2)+,d2
      moveq #\count-1,d7
.Lband\@:
      move.l (a2)+,d3
      add.l d2,d1
      add.l d2,d1
      add.l d3,d1
      beq.s .Lempty\@
      add.l d5,d1
      move.l d1,d0
      swap d0
      add.w d0,d0
      move.w (a4,d0.w),d0
      sub.w d6,d1
      muls.w d1,d0
      move.l d0,d1
      add.l d6,d0
      swap d0
      add.l d1,d1
      add.l d6,d1
      swap d1
      glide_store
      move.l d2,d1
      move.l d3,d2
      dbra d7,.Lband\@
      bra.s .Ldone\@
.Lempty\@:
      move.w a0,d0
      move.w a1,d1
      glide_store
      moveq #0,d1
      move.l d3,d2
      dbra d7,.Lband\@
.Ldone\@:
    .endm

/* ray_glide(was, now, s16 band[14][2], s16 column[2][20])
   Columns come out negated, the way the scroll table wants them. */
    .globl ray_glide
ray_glide:
    movem.l d2-d7/a2-a6,-(sp)
    movem.l 48(sp),a0-a1/a5-a6
    lea -GLIDE_SUMS(sp),sp
    movea.l sp,a2
    moveq #0,d0
    .rept GLIDE_SUMS/4
      move.l d0,(a2)+
    .endr
    lea 4(sp),a2
    lea 4*(GLIDE_ROWS+3)(sp),a3
    move.l #0x10000,d6
    suba.l a4,a4
    moveq #0,d5
    moveq #RAY_VERTS-1,d7
.Lglide_point:
    move.l (a0)+,d0
    move.l (a1)+,d1
    sub.w d0,d1
    moveq #-4,d3
    lsr.w #2,d0
    and.w d0,d3
    move.w d1,d2
    add.w d1,d5
    ext.l d2
    add.l d6,d2
    swap d0
    swap d1
    sub.w d0,d1
    adda.w d1,a4
    lsr.w #2,d0
    andi.w #-4,d0
    add.l d2,(a3,d0.w)
    ext.l d1
    add.l d6,d1
    add.l d1,(a2,d3.w)
    dbra d7,.Lglide_point
    move.w a4,d1
    muls.w #1725,d1
    swap d1
    ext.l d1
    addi.l #0x18000,d1
    muls.w #1725,d5
    swap d5
    ext.l d5
    addi.l #0x18000,d5
    move.l d5,-(sp)
    move.l d1,d5
    lea .Lglide_share,a4
    move.l #0x8000,d6
    .macro glide_store
      move.w d0,(a5)+
      move.w d1,(a5)+
    .endm
    glide_bands GLIDE_ROWS
    .purgem glide_store
    .macro glide_store
      neg.w d0
      neg.w d1
      move.w d1,2*GLIDE_COLS(a6)
      move.w d0,(a6)+
    .endm
    move.l (sp)+,d5
    movea.l a3,a2
    glide_bands GLIDE_COLS
    lea GLIDE_SUMS(sp),sp
    movem.l (sp)+,d2-d7/a2-a6
    rts

/* ray_lean(u16 *end0, u16 *end1, const s16 (*end)[2], bands)
   Sixteen lines for each band, from the last one up. */
    .globl ray_lean
ray_lean:
    movem.l d2-d5/a2-a5,-(sp)
    movem.l 36(sp),a0-a2
    move.w 50(sp),d0
    subq.w #1,d0
1:  move.w -(a2),d1
    move.w -(a2),d2
    move.w d1,d3
    swap d3
    move.w d1,d3
    move.l d3,d1
    move.l d3,d4
    move.l d3,d5
    movem.l d1/d3-d5,-(a1)
    movem.l d1/d3-d5,-(a1)
    move.w d2,d3
    swap d3
    move.w d2,d3
    move.l d3,d1
    move.l d3,d4
    move.l d3,d5
    movem.l d1/d3-d5,-(a0)
    movem.l d1/d3-d5,-(a0)
    dbra d0,1b
    movem.l (sp)+,d2-d5/a2-a5
    rts

/* ray_lights(const Sprite *was, const Sprite *now, Sprite *near,
              Sprite *far, band, column, links)
   Nine lights ride on the hull as it is shown. The tail consists of
   sprites and takes its exact place between the two poses. */
    .globl ray_lights
ray_lights:
    movem.l d2-d7/a2-a6,-(sp)
    movem.l 48(sp),a0-a5
    lea 72(a1),a1
    moveq #8,d7
.Llight:
    move.w (a0)+,d0
    move.l (a0)+,d1
    move.w (a0)+,d2
    move.l d1,2(a2)
    move.l d1,2(a3)
    move.w d0,d3
    subi.w #124,d3
    lsr.w #2,d3
    andi.w #-4,d3
    move.w d2,d4
    subi.w #116,d4
    lsr.w #3,d4
    andi.w #-2,d4
    move.w d0,d1
    cmpi.w #2*GLIDE_COLS,d4
    bhs.s 1f
    lea (a5,d4.w),a6
    sub.w (a6),d0
    sub.w 2*GLIDE_COLS(a6),d1
1:  move.w d0,(a2)
    move.w d1,(a3)
    addq.l #6,a2
    addq.l #6,a3
    move.w d2,d1
    cmpi.w #4*GLIDE_ROWS,d3
    bhs.s 2f
    lea (a4,d3.w),a6
    add.w (a6)+,d1
    add.w (a6),d2
2:  move.w d1,(a2)+
    move.w d2,(a3)+
    dbra d7,.Llight
    move.w 74(sp),d7
    subq.w #1,d7
    movea.w #21846,a5
    move.l #0x8000,d6
.Llink:
    move.w (a0)+,d0
    move.l (a0)+,d1
    move.w (a0)+,d2
    move.l d1,2(a2)
    move.l d1,2(a3)
    move.w (a1)+,d3
    move.w (a1),d4
    addq.l #4,a1
    move.w (a1)+,d5
    sub.w d0,d3
    sub.w d2,d5
    /* A long link hangs from a corner four pixels further out. */
    swap d1
    eor.w d1,d4
    btst #8,d4
    beq.s 2f
    moveq #4,d4
    btst #8,d1
    beq.s 1f
    neg.w d4
1:  add.w d4,d3
    add.w d4,d5
    /* MULS takes two cycles for every change of bit in its source. */
2:  move.w a5,d1
    muls.w d3,d1
    move.w a5,d4
    muls.w d5,d4
    move.l d4,d5
    move.l d1,d3
    move.l d3,d4
    add.l d4,d4
    add.l d6,d3
    add.l d6,d4
    swap d3
    swap d4
    add.w d0,d3
    add.w d0,d4
    move.w d3,(a2)
    move.w d4,(a3)
    move.l d5,d4
    add.l d4,d4
    add.l d6,d5
    add.l d6,d4
    swap d5
    swap d4
    add.w d2,d5
    add.w d2,d4
    addq.l #6,a2
    addq.l #6,a3
    move.w d5,(a2)+
    move.w d4,(a3)+
    dbra d7,.Llink
    movem.l (sp)+,d2-d7/a2-a6
    rts

/* ray_lift(u16 *shaft, const s16 *column)   only the hull's plane
   ray_columns(u16 *shaft, const s16 *column, v)   both planes */
    .globl ray_lift_plane,ray_columns
ray_lift_plane:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    .rept GLIDE_COLS
      move.w (a1)+,(a0)+
      addq.l #2,a0
    .endr
    rts
ray_columns:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    move.w 14(sp),d0
    .rept GLIDE_COLS
      move.w (a1)+,(a0)+
      move.w d0,(a0)+
    .endr
    rts

    .section .rodata
    .align 2
.Lglide_share:
    .include "glide.inc"
