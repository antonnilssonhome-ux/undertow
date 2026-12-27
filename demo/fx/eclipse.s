#if LINK_HORIZON
#include "waterline.inc"
    .section .rodata.eclipse,"a"
    .balign 4
    .globl sunrise
sunrise:
    .incbin "sunrise.bin"

    .section .text.eclipse,"ax"
    .globl sun_lines
/* Two discs of equal radius separate along X. In each row the visible
   chord is at most the distance between their centres. Its midpoint
   slides towards the bright limb while the overlap is still partial. */
sun_lines:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    move.l 12(sp),d0
    move.l 16(sp),d1
    movem.l d2-d7/a2,-(sp)
    move.w 50(sp),d4
    move.w 54(sp),d5
    move.w 58(sp),d6
    lea root8,a2
    moveq #0,d3
    moveq #16,d7
1:  .rept 8
    moveq #0,d2
    tst.l d0
    bmi.s 2f
    move.b (a2,d0.l),d2
2:  cmp.w d4,d2
    bls.s 3f
    sub.w d4,d2
    add.w d5,d2
    move.w d2,(a1)+
    move.w d4,d2
    bra.s 4f
3:  move.w d5,(a1)+
4:  move.w d6,(a1)+
    sub.w d3,d2
    move.w d2,(a0)+
    clr.w (a0)+
    addq.w #1,d3
    add.l d1,d0
    subq.l #2,d1
    .endr
    dbra d7,1b
    movem.l (sp)+,d2-d7/a2
    rts

    .globl sun_reflect
/* Compose the already calculated silhouette with the two-wavelength
   reflection, retaining the exact water phase used by Horizon. */
sun_reflect:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    movem.l d2-d3/a2-a3,-(sp)
    lea 544(a0),a2
    lea 544(a1),a3
    move.w #136,d0
    moveq #10,d2
1:  .rept 8
    move.w (a2),d1
    add.w d0,d1
    lsl.w #2,d1
    move.w (a0,d1.w),d3
    move.w (a1,d1.w),d1
    add.w d1,(a3)
    add.w d3,(a2)
    addq.l #4,a2
    addq.l #4,a3
    addq.w #1,d0
    .endr
    dbra d2,1b
    movem.l (sp)+,d2-d3/a2-a3
    rts

    .globl eclipse_irq,eclipse_reset
eclipse_irq:
    move.l #0x40000010,4(a6)
    move.l (a5)+,(a6)
    cmpa.l sea_line.w,a5
    bne.s 1f
    move.l d0,-(sp)
    waterline
    move.l (sp)+,d0
    rte
1:  cmpa.l sea_end.w,a5
    bcs.s 2f
    move.w #0x8aff,4(a6)
2:  rte

eclipse_reset:
    movea.l scan_data,a5
    movea.l #0xc00000,a6
    lea 548(a5),a1
    move.l a1,sea_line.w
    lea 892(a5),a1
    move.l a1,sea_end.w
    move.l #0x8c818a00,4(a6)
    move.l #0x40000010,4(a6)
    move.l (a5)+,(a6)
    rts

    .section .bss.sea,"aw",@nobits
    .align 2
sea_line:
    .space 4
sea_end:
    .space 4
#endif
