/* Allocate only the tiles that can be touched by this frame's projected
   faces. Emit triangles sorted by Y and translated to their own left tile.
   XY is a single long, so an exchange moves both screen coordinates.
   The last argument lists runs of faces, each one less than its length,
   up to a negative number. One face is left out between two runs. */
    .text
    .align 2
    .globl ray_gather
ray_gather:
    movem.l d2-d7/a2-a6,-(sp)
    movem.l 48(sp),a0-a4
    movea.l 68(sp),a6
    move.w (a6)+,d7
    move.l a6,-(sp)
    move.l #0x01400000,d0
    movea.l a3,a5
    .rept 28
      move.l d0,(a5)+
    .endr
.Lray_gather:
    movem.w (a1)+,d0-d3
    move.l (a0,d0.w),d0
    move.l (a0,d1.w),d1
    move.l (a0,d2.w),d2
    move.l (a4,d3.w),(a2)
    cmp.w d0,d1
    bge.s 1f
    exg d0,d1
1:  cmp.w d1,d2
    bge.s 3f
    exg d1,d2
    cmp.w d0,d1
    bge.s 3f
    exg d0,d1
3:  move.w d2,d4
    sub.w d0,d4
    beq.s .Lray_flat
    cmpi.w #63,d4
    bhi.s .Lray_steep
    /* Strips crossed after the first, and the place to enter below. */
    moveq #-8,d5
    and.w d0,d5
    move.w d2,d3
    subq.w #1,d3
    sub.w d5,d3
    andi.w #-8,d3
    lsr.w #1,d5
    lea (a3,d5.w),a5
    neg.w d3
    lea .Lray_strips+64,a6
    adda.w d3,a6
    move.w d0,d6
    add.w d6,d6
    add.w d6,d6
    sub.w d1,d2
    sub.w d0,d1
    swap d0
    swap d1
    swap d2
    move.w d0,d4
    move.w d0,d5
    cmp.w d4,d1
    bge.s 1f
    move.w d1,d4
    bra.s 2f
.Lray_flat:
    bra.w .Lray_skip
.Lray_steep:
    bra.w .Lray_bad
1:  move.w d1,d5
2:  cmp.w d4,d2
    bge.s 3f
    move.w d2,d4
    bra.s 4f
3:  cmp.w d5,d2
    ble.s 4f
    move.w d2,d5
4:  andi.w #-8,d4
    sub.w d4,d5
    cmpi.w #71,d5
    bhi.s .Lray_steep
    add.w d4,d5
    cmp.w d4,d5
    beq.s .Lray_flat
    addq.l #4,a2
    sub.w d4,d0
    sub.w d4,d1
    sub.w d4,d2
    move.w d0,(a2)+
    move.w d1,(a2)+
    move.w d2,(a2)+
    swap d1
    swap d2
    move.w d1,(a2)+
    move.w d2,(a2)+
    move.w d6,(a2)+
    move.w d4,d3
    add.w d3,d3
    add.w d3,d3
    move.w d3,(a2)+
#ifdef GEO_STATS
    add.w d1,d2
    add.w d2,ray_spans
#endif
    jmp (a6)
.Lray_strips:
    .irp n,0,1,2,3,4,5,6,7,8
      cmp.w (a5)+,d4
      blt.s .Lray_wider\n
.Lray_left\n:
      cmp.w (a5)+,d5
      bgt.s .Lray_longer\n
.Lray_right\n:
    .endr
    dbra d7,.Lray_gather
    bra.w .Lray_run
    .irp n,0,1,2,3,4,5,6,7,8
.Lray_wider\n:
      move.w d4,-2(a5)
      bra.s .Lray_left\n
.Lray_longer\n:
      move.w d5,-2(a5)
      bra.s .Lray_right\n
    .endr
.Lray_skip:
    dbra d7,.Lray_gather
.Lray_run:
    movea.l (sp),a6
    move.w (a6)+,d7
    bmi.s 1f
    move.l a6,(sp)
    addq.l #8,a1
    bra.w .Lray_gather
1:  addq.l #4,sp
    move.l a2,d0
    movem.l (sp)+,d2-d7/a2-a6
    rts
.Lray_bad:
#ifdef GEO_STATS
    addq.w #1,ray_large
#endif
    bra.s .Lray_skip

/* Turn each non-empty strip into a dense run of patterns. Clear the
   visible 40 entries only in rows used on the last visit to this page.
   The rasterizer adds each face's displacement to the eight pointers. */
    .globl ray_layout
ray_layout:
    movem.l d2-d7/a2-a6,-(sp)
    move.w 78(sp),d7
    ble.s .Lray_clean
    movea.l 72(sp),a4
    moveq #0,d0
    moveq #0,d1
    moveq #0,d2
    moveq #0,d3
    moveq #0,d4
    moveq #0,d5
    moveq #0,d6
    suba.l a0,a0
    suba.l a5,a5
    suba.l a6,a6
    subq.w #1,d7
.Lray_dirty:
    lea -48(a4),a4
    movem.l d0-d6/a0/a5-a6,-(a4)
    movem.l d0-d6/a0/a5-a6,-(a4)
    dbra d7,.Lray_dirty
.Lray_clean:
    movem.l 48(sp),a0-a3
    move.w 66(sp),d5
    move.w 70(sp),d6
    moveq #27,d7
    lea .Lray_full_row(pc),a6
.Lray_row:
    move.w (a0)+,d1
    move.w (a0)+,d2
    sub.w d1,d2
    bgt.s 1f
    lea 32(a3),a3
    bra.w .Lray_full_row
1:  addq.w #7,d2
    lsr.w #3,d2
    sub.w d2,d6
    bcs.w .Lray_overflow
    move.w d1,d3
    lsr.w #2,d1
    lea (a1,d1.w),a5
    add.w d3,d3
    add.w d3,d3
    movea.l a2,a4
    suba.w d3,a4
    .rept 8
      move.l a4,(a3)+
      addq.l #4,a4
    .endr
    move.w d2,d3
    lsl.w #5,d3
    adda.w d3,a2
    neg.w d2
    add.w d2,d2
    add.w d2,d2
    jmp (a6,d2.w)
    .rept 40
      move.w d5,(a5)+
      addq.w #1,d5
    .endr
.Lray_full_row:
    lea 128(a1),a1
    dbra d7,.Lray_row
    move.w 70(sp),d0
    sub.w d6,d0
    movem.l (sp)+,d2-d7/a2-a6
    rts
.Lray_overflow:
    moveq #-1,d0
    movem.l (sp)+,d2-d7/a2-a6
    rts

/* Flat-top and flat-bottom trapezoids in the Mega Drive tile layout.
   The first edge is Q8.8. The second keeps its fraction at the top
   of a long and its integer in the low byte. ADDX carries the fraction
   straight into that byte. The two bytes between absorb overflows from
   negative slopes for up to 63 steps. Splice both integer bytes into
   a single table index, valid whichever edge is farther left. */
    .globl ray_paint
ray_paint:
    movem.l d2-d7/a2-a6,-(sp)
    movea.l 48(sp),a6
    lea .Lray_jump+4096,a2
    lea .Lray_code,a3
    bra.w .Lray_test
.Lray_triangle:
    movea.l (a6)+,a4
    movem.w (a6)+,d0-d6
    movea.l 56(sp),a0
    adda.w d5,a0
    adda.w d5,a4
    movea.w d6,a5
    lea .Lray_delta,a1
    sub.w d0,d2
    sub.w d0,d1
    lsl.w #7,d2
    lsl.w #7,d1
    move.w d4,-(sp)
    add.w d4,d4
    add.w d4,d2
    move.w d2,d5
    sub.w d1,d5
    move.w (a1,d5.w),-(sp)
    move.w d0,d4
    lsl.w #8,d0
    addi.w #128-2048,d0
    move.w d1,d5
    add.w d1,d5
    add.w d0,d5
    move.w d5,-(sp)
    move.w d3,d6
    add.w d3,d3
    add.w d3,d2
    moveq #0,d3
    move.w (a1,d2.w),d3
    add.w d6,d1
    add.w d6,d1
    move.w (a1,d1.w),d2
    /* Half a pixel above, the first column below. */
    move.l #0x80000000,d1
    move.b d4,d1
    ror.l #8,d3
    moveq #0,d4
    subq.w #1,d6
    bmi.s .Lray_bottom
.Lray_line:
    move.w d0,d5
    move.b d1,d5
    add.w d5,d5
    move.w (a2,d5.w),d5
    /* A5 already holds the sign-extended tile displacement. Add a
       long from the scanline table in the source-addressing slot. */
    movea.l a5,a1
    adda.l (a0)+,a1
    move.l (a4)+,d7
    jmp (a3,d5.w)
.Lray_next:
    add.w d2,d0
    add.l d3,d1
    addx.b d4,d1
    dbra d6,.Lray_line
.Lray_done:
    tst.l d6
    bmi.s .Lray_test
.Lray_bottom:
    moveq #-1,d6
    move.w (sp)+,d0
    move.w (sp)+,d2
    move.w (sp)+,d6
    subq.w #1,d6
    bpl.s .Lray_line
.Lray_test:
    cmpa.l 52(sp),a6
    bne.w .Lray_triangle
    movem.l (sp)+,d2-d7/a2-a6
    rts

    .globl ray_clear
ray_clear:
    movea.l 4(sp),a0
    move.w 10(sp),d0
    subq.w #1,d0
    bmi.s 2f
    movem.l d2-d7/a2,-(sp)
    /* Enter an eight-tile run at its first live store. The remainder
       of a page then takes one loop branch per 256 bytes. */
    move.w d0,d1
    not.w d1
    andi.w #7,d1
    lsl.w #2,d1
    lsr.w #3,d0
    moveq #0,d2
    moveq #0,d3
    moveq #0,d4
    moveq #0,d5
    moveq #0,d6
    moveq #0,d7
    suba.l a1,a1
    suba.l a2,a2
    jmp 1f(pc,d1.w)
1:  .rept 8
      movem.l d2-d7/a1-a2,-(a0)
    .endr
    dbra d0,1b
    movem.l (sp)+,d2-d7/a2
2:  rts

    .include "manta_spans.inc"
    .ifndef RAY_SPLIT_DDA
        .error "Rebuild manta_spans.inc with geometry/generate.py"
    .endif
