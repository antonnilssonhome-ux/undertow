    .include "rx_basis.inc"

    .section .rodata
    .align 2
    .globl rx_tiles,rx_body,rx_halo,rx_release,rx_turn,rx_notes,rx_glints
    .globl rx_ripple,rx_paths,rx_meters
rx_tiles:
    .incbin "rx_tiles.bin"
rx_glints:
    .incbin "rx_glints.bin"
rx_body:
    .incbin "rx_body.bin"
    .globl rx_solo
rx_solo:
    .incbin "rx_solo.bin"
rx_halo:
    .incbin "rx_halo.bin"
rx_release:
    .incbin "rx_release.bin"
rx_field:
    .incbin "rx_field.bin"
rx_wire:
    .incbin "rx_wire.bin"
rx_ripple:
    .incbin "rx_ripple.bin"
rx_aperture:
    .incbin "rx_aperture.bin"
rx_turn:
    .incbin "rx_turn.bin"
rx_paths:
    .incbin "rx_paths.bin"
rx_meters:
    .incbin "rx_meters.bin"
rx_notes:
    .incbin "rx_notes.bin"
rx_stamps:
    .incbin "rx_stamps.bin"
    .include "rx_dispatch.inc"
rx_ranks:
    .incbin "rx_ranks.bin"
    .align 2
rx_polar:
    .incbin "rx_polar.bin"
rx_rows:
    .incbin "rx_rows.bin"
rx_wave:
    .incbin "rx_wave.bin"
rx_coords:
    .incbin "rx_coords.bin"

/* A moving Fourier basis gives the X, Y and depth of every knot sample.
   The rows are signed Q8.8. The centre bias includes half a pixel. */
    .text
    .globl rx_project
rx_project:
    movem.l d2-d7/a2-a6,-(sp)
    movea.l 48(sp),a6
    movea.l 52(sp),a5
    move.w #0x8080,d5
    move.w #0x8080,d6
    moveq #2,d7
.Lrx_axis:
    cmpi.w #1,d7
    bne.s .Lrx_oscillators
    cmpi.w #3,58(sp)
    beq.w .Lrx_axis_y
.Lrx_oscillators:
    lea rx_rows+216,a0
    movem.w (a6)+,d0-d4
    .irp value,d0,d1,d2,d3,d4
      move.w (a0,\value\().w),\value
    .endr
    lea rx_wave,a0
    lea (a0,d1.w),a1
    lea (a0,d2.w),a2
    lea (a0,d3.w),a3
    lea (a0,d4.w),a4
    adda.w d0,a0
    move.w #1020,d4
    addq.l #2,a5
    move.w 58(sp),d0
    beq.w .Lrx_trefoil
    subq.w #1,d0
    beq.w .Lrx_link
    subq.w #1,d0
    beq.w .Lrx_iris
    rx_helix
    bra.w .Lrx_extend
.Lrx_axis_y:
    addq.l #2,a5
    movem.w (a6)+,d0-d4
    tst.w d0
    beq.w .Lrx_straight
    move.w #1020,d4
    lea rx_rows+216,a0
    move.w (a0,d0.w),d0
    lea rx_wave,a0
    adda.w d0,a0
    rx_fold
    bra.w .Lrx_extend
.Lrx_straight:
    rx_line
.Lrx_extend:
    /* Open ends. Extend the tangent through the clipping margin. */
    .irp half,2-RX_STEP,-RX_COUNT-2
      move.w \half+2(a5),d0
      add.w d0,d0
      sub.w \half+4(a5),d0
      move.w d0,\half(a5)
      move.w \half+RX_COUNT(a5),d0
      add.w d0,d0
      sub.w \half+RX_COUNT-2(a5),d0
      move.w d0,\half+RX_COUNT+2(a5)
    .endr
    bra.w .Lrx_end_axis
.Lrx_link:
    rx_link
    /* Two independent closed loops. */
    move.w -RX_COUNT-6(a5),2-RX_STEP(a5)
    move.w 4-RX_STEP(a5),-RX_COUNT-4(a5)
    move.w -2(a5),-RX_COUNT-2(a5)
    move.w -RX_COUNT(a5),(a5)
    bra.w .Lrx_end_axis
.Lrx_iris:
    rx_iris
    bra.w .Lrx_closed
.Lrx_trefoil:
    rx_trefoil
.Lrx_closed:
    move.w -2(a5),2-RX_STEP(a5)
    move.w 4-RX_STEP(a5),(a5)
    move.w -RX_COUNT(a5),-RX_COUNT-4(a5)
    move.w -RX_COUNT-6(a5),-RX_COUNT-2(a5)
.Lrx_end_axis:
    addq.l #2,a5
    move.w d6,d5
    move.w #0x0080,d6
    dbra d7,.Lrx_axis
    movem.l (sp)+,d2-d7/a2-a6
    rts

    .globl rx_clear
rx_clear:
    movem.l d2-d7,-(sp)
    movea.l 28(sp),a0
    lea rx_field,a1
    moveq #0,d0
    moveq #0,d1
    moveq #0,d2
    moveq #0,d3
    moveq #0,d4
    moveq #0,d5
    moveq #0,d6
    moveq #0,d7
    .rept 28
      lea 64(a0),a0
      movem.l d0-d7,-(a0)
      movem.l d0-d7,-(a0)
      lea 64(a0),a0
      .rept 16
        move.l (a1)+,(a0)+
      .endr
    .endr
    movem.l (sp)+,d2-d7
    rts

    .globl rx_arc
rx_arc:
    movea.l 4(sp),a0
    move.w 10(sp),d0
    lsl.w #3,d0
    move.w d0,d1
    lsl.w #3,d0
    sub.w d1,d0
    lea rx_wire,a1
    adda.w d0,a1
    /* A high priority arc brightens the back wall. Leave the coils
       alone, including any dim, low priority slivers on their rims. */
    moveq #31,d1
    .rept 2
      .irp col,0,2,4,6,8,10,12,14,16,18,20,22,24,26
        move.w (a1)+,d0
        cmp.b \col(a0),d1
        blo.s 1f
        move.w d0,\col(a0)
1:
      .endr
      lea 128(a0),a0
    .endr
    rts

/* The narrowing coil moves completely to A for the last solo note.
   The lift then opens from the centre of B in 16-pixel steps. */
    .globl rx_open
rx_open:
    move.l a2,-(sp)
    movea.l 8(sp),a0
    lea rx_aperture,a1
    move.w 14(sp),d0
    add.w d0,d0
    move.w .Lrx_gaps(pc,d0.w),d0
    lea .Lrx_full(pc,d0.w),a2
    moveq #27,d1
    bra.s .Lrx_row
.Lrx_gaps:
    .word .Lrx_centre-.Lrx_full,.Lrx_middle-.Lrx_full,.Lrx_outer-.Lrx_full,0
.Lrx_row:
    jmp (a2)
.Lrx_full:
    move.l (a1),(a0)
    move.l 28(a1),28(a0)
.Lrx_outer:
    move.l 4(a1),4(a0)
    move.l 24(a1),24(a0)
.Lrx_middle:
    move.l 8(a1),8(a0)
    move.l 20(a1),20(a0)
.Lrx_centre:
    move.l 12(a1),12(a0)
    move.l 16(a1),16(a0)
    lea 128(a0),a0
    lea 32(a1),a1
    dbra d1,.Lrx_row
    movea.l (sp)+,a2
    rts

/* The hardware name word is also the depth and coverage comparison.
   No separate Z buffer, material pass or unpacking pass is necessary. */
    .globl rx_paint
rx_paint:
    movem.l d2-d7/a2-a6,-(sp)
    movea.l 48(sp),a2
    move.l 52(sp),d6
    sub.l #256,d6
    lea rx_polar,a3
    lea rx_coords,a4
    lea rx_refs,a5
    lea .Lrx_finish(pc),a6
    move.w 58(sp),d0
    cmpi.w #5,d0
    bne.s .Lrx_ordinary
    lea 42(a3),a3
    moveq #3,d0
.Lrx_ordinary:
    lsl.w #2,d0
    move.l .Lrx_coat(pc,d0.w),d7
    move.w d7,-(sp)
    addq.l #2,a2
    bsr.s .Lrx_half
    move.w (sp)+,d7
    swap d7
    addq.l #4,a2
    bsr.s .Lrx_half
    movem.l (sp)+,d2-d7/a2-a6
    rts
.Lrx_coat:
    .word 2048,2048,3072,4096,2048,2048,3072,4096,5120,5120
.Lrx_half:
    move.w #RX_COUNT/2-1,d7
.Lrx_sample:
    move.w 2(a2),d1
    sub.w -2(a2),d1
    lsl.w #4,d1
    andi.w #8064,d1
    move.w RX_STEP+2(a2),d2
    sub.w RX_STEP-2(a2),d2
    lsr.w #2,d2
    andi.w #126,d2
    or.w d2,d1
    move.w (a3,d1.w),d3
    bpl.s .Lrx_flat
    cmpi.w #0xc000,d3
    blo.s .Lrx_test_turn
    andi.w #0x3fff,d3
    cmpi.w #512,(a2)
    blo.s .Lrx_flat
    addi.w #256,d3
    bra.s .Lrx_flat
.Lrx_test_turn:
    /* Only slow samples reach here. Twice the centre minus its
       neighbours points outwards. Test the dominant axis of the
       normal, tolerating one pixel of projection rounding. */
    tst.b d3
    bmi.s .Lrx_test_y
    move.w (a2),d1
    add.w d1,d1
    sub.w 2(a2),d1
    sub.w -2(a2),d1
    bra.s .Lrx_curvature
.Lrx_test_y:
    move.w RX_STEP(a2),d1
    add.w d1,d1
    sub.w RX_STEP+2(a2),d1
    sub.w RX_STEP-2(a2),d1
.Lrx_curvature:
    cmpi.w #8,d1
    bge.s .Lrx_arc
    cmpi.w #-8,d1
    ble.s .Lrx_reverse
    andi.w #0x1f00,d3
    bra.s .Lrx_flat
.Lrx_reverse:
    eori.w #32,d3
.Lrx_arc:
    andi.w #60,d3
    lsl.w #6,d3
    addi.w #RX_ARC,d3
.Lrx_flat:
    move.w 2*RX_STEP(a2),d1
    swap d7
    add.w d7,d1
    swap d7
    move.l (a4,d1.w),d0
    move.w RX_STEP(a2),d1
    addi.w #1024,d1
    move.l (a4,d1.w),d4
    move.w (a2)+,d1
    add.l (a4,d1.w),d4
    add.w d4,d0
    movea.l d6,a0
    adda.w d0,a0
    swap d0
    swap d4
    add.w d4,d3
    move.w d3,d5
    andi.w #3,d5
    add.w d5,d5
    andi.w #-4,d3
    movea.l (a5,d3.w),a1
    move.w (a1,d5.w),d5
    addq.l #8,a1
    /* The four nearest cells are shared by all directions and speeds. */
    .irp addr,-130,-128,-2,0
      move.w (a1)+,d1
      add.w d0,d1
      cmp.w \addr(a0),d1
      bls.s 1f
      move.w d1,\addr(a0)
1:
    .endr
    jmp (a6,d5.w)
.Lrx_write:
    .rept RX_MAX
      move.w (a1)+,d1
      add.w d0,d1
      adda.w (a1)+,a0
      cmp.w (a0),d1
      bls.s 1f
      move.w d1,(a0)
1:
    .endr
.Lrx_finish:
    .if (.Lrx_finish-.Lrx_write) != (RX_STRIDE*RX_MAX)
    .error "Reactor kernel stride"
    .endif
    dbra d7,.Lrx_sample
    rts

/* The star shows its corners, so there the nearest sample must win every
   cell, whatever its colour. It never crosses itself and one surface is
   enough. Clear only that one, and repair the two rows of the back wall
   that the arcs may have crossed. */
    .globl rx_sweep
rx_sweep:
    movem.l d2-d7,-(sp)
    movea.l 28(sp),a0
    lea 27*128+64(a0),a0
    moveq #0,d0
    moveq #0,d1
    moveq #0,d2
    moveq #0,d3
    moveq #0,d4
    moveq #0,d5
    moveq #0,d6
    moveq #0,d7
    .rept 27
      movem.l d0-d7,-(a0)
      movem.l d0-d7,-(a0)
      lea -64(a0),a0
    .endr
    movem.l d0-d7,-(a0)
    movem.l d0-d7,-(a0)
    lea 13*128+64(a0),a0
    lea rx_field+13*64,a1
    .rept 2
      .rept 16
        move.l (a1)+,(a0)+
      .endr
      lea 64(a0),a0
    .endr
    movem.l (sp)+,d2-d7
    rts

/* A second table holds the winning distance of every cell. Its high byte
   is the age of the picture, counted down, so it never needs clearing. */
    .globl rx_weave
rx_weave:
    movem.l d2-d7/a2-a6,-(sp)
    movea.l 48(sp),a2
    move.l 52(sp),d6
    move.w 58(sp),d2
    lsl.w #8,d2
    addi.l #RX_NEAR-256,d6
    lea rx_polar,a3
    lea rx_coords,a4
    lea rx_pairs,a5
    addq.l #2,a2
    bsr.s .Lrw_half
    addq.l #4,a2
    bsr.s .Lrw_half
    movem.l (sp)+,d2-d7/a2-a6
    rts
.Lrw_half:
    moveq #RX_COUNT/2-1,d7
.Lrw_sample:
    move.w 2(a2),d1
    sub.w -2(a2),d1
    lsl.w #4,d1
    andi.w #8064,d1
    move.w RX_STEP+2(a2),d3
    sub.w RX_STEP-2(a2),d3
    lsr.w #2,d3
    andi.w #126,d3
    or.w d3,d1
    move.w (a3,d1.w),d3
    moveq #3,d5
    and.w d3,d5
    andi.w #0x1f00,d3
    /* The last block of depths keeps every level on the front surface. */
    move.w 2*RX_STEP(a2),d1
    addi.w #5120,d1
    move.w (a4,d1.w),d0
    move.w RX_STEP(a2),d1
    addi.w #1024,d1
    move.l (a4,d1.w),d4
    move.w (a2)+,d1
    add.l (a4,d1.w),d4
    movea.l d6,a0
    adda.w d4,a0
    swap d4
    add.w d4,d3
    add.w d3,d3
    movem.l (a5,d3.w),a1/a6
    add.w d5,d5
    move.w (a6,d5.w),d5
    addq.l #8,a6
    move.l a6,d3
    /* The four nearest cells depend only on the place within a cell. */
    lea rx_ranks,a6
    adda.w d4,a6
    .irp addr,-130,-128,-2,0
      move.b (a6)+,d2
      move.w (a1)+,d1
      cmp.w \addr(a0),d2
      bpl.s 1f
      move.w d2,\addr(a0)
      add.w d0,d1
      move.w d1,\addr-RX_NEAR(a0)
1:
    .endr
    movea.l d3,a6
    jmp .Lrw_write(pc,d5.w)
.Lrw_write:
    .rept RX_NEAR_MAX
      move.b (a6)+,d2
      move.w (a1)+,d1
      adda.w (a1)+,a0
      cmp.w (a0),d2
      bpl.s 1f
      move.w d2,(a0)
      add.w d0,d1
      move.w d1,-RX_NEAR(a0)
1:
    .endr
.Lrw_finish:
    .if (.Lrw_finish-.Lrw_write) != (RX_RANK_STRIDE*RX_NEAR_MAX)
    .error "Reactor rank stride"
    .endif
    dbra d7,.Lrw_sample
    rts
