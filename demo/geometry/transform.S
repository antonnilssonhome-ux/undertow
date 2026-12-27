/* A row of signed products corresponds to one current matrix coefficient.
   The point routine chooses new rows each frame. Each pair of mirror points
   then needs a sum and a difference, plus its moving hinge displacement.
   All three axes, including the tail, use the same body of instructions. */
    .include "manta_axes.inc"
    .section .rodata
    .align 2
.Lray_products:
    .incbin "ray_product.bin"

    .text
    .globl ray_project
ray_project:
    movem.l d2-d7/a2-a6,-(sp)
    movea.l 48(sp),a4
    movea.l 64(sp),a5
    lea 3*RAY_STRIDE(a5),a6
    moveq #2,d7
.Lray_axis:
    lea .Lray_products+132*256+112,a3
    move.w (a4)+,d0
    ext.l d0
    lsl.l #8,d0
    lea (a3,d0.l),a0
    move.w (a4)+,d0
    ext.l d0
    lsl.l #8,d0
    lea (a3,d0.l),a1
    move.w (a4)+,d0
    ext.l d0
    lsl.l #8,d0
    lea (a3,d0.l),a2
    movea.l 52(sp),a3
    ray_axis
    movea.l 56(sp),a3
    .rept RAY_TAIL
      add.w d5,d4
      move.w (a3)+,d0
      move.w (a3)+,d1
      move.w (a0,d0.w),d2
      add.w (a1,d1.w),d2
      add.w d4,d2
      move.w d2,(a5)+
    .endr
    dbra d7,.Lray_axis
    movea.l 64(sp),a0
    movea.l 60(sp),a1
    movea.l 68(sp),a2
    movem.w (a4),d4-d6
    move.l #32768,d3
    moveq #RAY_VERTS-1,d7

    .macro ray_screen
      move.w 2*RAY_STRIDE(a0),d0
      asr.w #7,d0
      neg.w d0
      add.w d6,d0
      add.w d0,d0
      move.w (a2,d0.w),d2
      move.w RAY_STRIDE(a0),d1
      move.w (a0)+,d0
      muls.w d2,d0
      muls.w d2,d1
      add.l d3,d0
      add.l d3,d1
      swap d0
      swap d1
      add.w d4,d0
      add.w d5,d1
    .endm
.Lray_body:
    ray_screen
    cmpi.w #319,d0
    bhi.s .Lclip_x
.Lray_x:
    cmpi.w #223,d1
    bhi.s .Lclip_y
.Lray_y:
    move.w d0,(a1)+
    move.w d1,(a1)+
    dbra d7,.Lray_body
    moveq #RAY_TAIL-1,d7
.Lray_tail:
    ray_screen
    move.w d0,(a1)+
    move.w d1,(a1)+
    dbra d7,.Lray_tail
    movem.l (sp)+,d2-d7/a2-a6
    rts
.Lclip_x:
    tst.w d0
    bmi.s 1f
    move.w #319,d0
    bra.s .Lray_x
1:  moveq #0,d0
    bra.s .Lray_x
.Lclip_y:
    tst.w d1
    bmi.s 2f
    move.w #223,d1
    bra.s .Lray_y
2:  moveq #0,d1
    bra.s .Lray_y
