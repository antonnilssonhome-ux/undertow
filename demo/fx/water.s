/* The first IRQ reloads the line counter for the water. Starting at line 127,
   the handler sends both vertical scrolls from the frame's newly committed table.
   The sky uses normal DAC levels, its moving reflection the shadow range. */
#include "waterline.inc"
    .section .text.water,"ax"
    .globl water_irq
water_irq:
    move.l d0,-(sp)
    moveq #0,d0
    move.b 0xc00008,d0
    cmpi.w #127,d0
    bcs.s 3f
    cmpi.w #223,d0
    bcc.s 4f
    move.l a0,-(sp)
    movea.l scan_data,a0
    add.w d0,d0
    add.w d0,d0
    move.l #0x40000010,0xc00004
    move.l 4(a0,d0.w),0xc00000
    movea.l (sp)+,a0
    cmpi.w #540,d0
    bne.s 1f
    waterline
    bra.s 4f
1:  cmpi.w #884,d0
    bcs.s 4f
    move.w #0x8aff,0xc00004
    bra.s 4f
3:  move.w #0x8a00,0xc00004
4:  move.l (sp)+,d0
    rte

/* Deep wave and capillary wave. The wavelengths shorten towards the
   horizon. Three short shifts replace a multiply on every line. */
    .globl water_lines
water_lines:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    movem.l d2-d5/a2-a3,-(sp)
    movea.l 36(sp),a2
    movea.l 40(sp),a3
    move.w 46(sp),d2
    move.w 50(sp),d3
    move.w 54(sp),d4
    sub.w d3,d2
    .set row,0
    .rept 88
    move.w 2*((row*37-row*row/6)&255)(a2),d0
    move.w 2*((row*121-row*row/3)&255)(a3),d1
    move.w d1,d5
    asr.w #6,d5
    .if row<22
    asr.w #7,d0
    asr.w #1,d5
    .elseif row<51
    asr.w #6,d0
    .else
    asr.w #5,d0
    .endif
    add.w d5,d0
    add.w d3,d0
    move.w d0,(a0)+
    add.w d2,d0
    move.w d0,(a0)+
    asr.w #7,d1
    addi.w #(-3-row*5/2),d1
    move.w d1,d5
    add.w d4,d5
    move.w d5,(a1)+
    move.w d1,(a1)+
    .set row,row+1
    .endr
    movem.l (sp)+,d2-d5/a2-a3
    rts

    .section .text.ripples,"ax"
    .globl title_flash
title_flash:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    move.w 14(sp),d0
    lsl.w #8,d0
    move.l a2,-(sp)
    lea .white,a2
    adda.w d0,a2
    moveq #0,d0
    .rept 64
    move.b (a0)+,d0
    move.b (a2,d0.w),d1
    andi.b #15,d1
    move.b d1,(a1)+
    move.b (a0)+,d0
    move.b (a2,d0.w),(a1)+
    .endr
    movea.l (sp)+,a2
    rts

    .globl tide_gather
tide_gather:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    movem.l d2-d4/a2-a4,-(sp)
    movea.l 36(sp),a2
    movea.l 40(sp),a3
    lea .shine(pc),a4
    move.w 46(sp),d0
    moveq #0,d4
    .set k,1
    .rept 47
    move.w (a2)+,d1
    add.w 2(a2),d1
    addq.w #1,d1
    asr.w #1,d1
    move.w (a2),d2
    sub.w (a3),d2
    move.w d2,d3
    addq.w #8,d3
    asr.w #4,d3
    sub.w d3,d2
    add.w d2,d1
    move.w d1,(a3)+
    sub.w (a2),d1
    sub.w d0,d1
    asr.w #3,d1
    andi.w #255,d1
    move.b (a4,d1.w),d4
    move.b d4,k(a0)
    move.b d4,51+k(a0)
    move.b d4,104+2*k(a0)
    move.b d4,105+2*k(a0)
    .set k,k+1
    .endr
    movem.l (sp)+,d2-d4/a2-a4
    moveq #0,d0
    .include "ripples.inc"
    rts
.shine:
    .byte 0,0x0e,0xee,0xee,0x0b,0xbe,0x0a,0xba,0xab
    .fill 119,1,0xb9
    .space 128
    .section .rodata.afterglow,"a"
    .balign 2
    .globl afterglow
afterglow:
    .incbin "afterglow.pal"
.white:
    .incbin "flash.bin"
    .section .text.water,"ax"

#if LINK_FLIGHT
/* Match the two wavelengths used by water_lines above. The two
   scroll pairs now share one pass. Enter at the first exposed row. */
    .set row,0
    .rept 88
    .if row<22
    .word 2*((row*37-row*row/6)&255)
    .word 4*((row*121-row*row/3)&255)
    .else
    .if row<51
    .word 2*((row*37-row*row/6)&255)+1024
    .else
    .word 2*((row*37-row*row/6)&255)+2048
    .endif
    .word 4*((row*121-row*row/3)&255)+2048
    .endif
    .word (-3-row*5/2)
    .set row,row+1
    .endr
    .globl halo_edges
/* Keep the outgoing sky above the rising wave and its distorted
   reflection below. Each reflected scanline of the gate reuses the
   corresponding direct projection. The same ripple moves both layers. */
halo_edges:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    move.w 14(sp),d0
    move.w 18(sp),d1
    movem.l d2-d6/a2-a4,-(sp)
    move.w 54(sp),d2
    move.w 58(sp),d3
    movea.l a0,a2
    movea.l a1,a3
    lsr.w #2,d0
    beq.s 2f
    subq.w #1,d0
1:  .set offset,2
    .rept 4
    move.w d3,offset(a2)
    move.w d2,offset(a3)
    .set offset,offset+4
    .endr
    lea 16(a2),a2
    lea 16(a3),a3
    dbra d0,1b
2:  move.w d1,d0
    subi.w #224,d1
    beq.s 4f
    lsl.w #2,d0
    adda.w d0,a0
    adda.w d0,a1
    movea.l 60(sp),a2
    movea.l 64(sp),a3
    lea halo_edges(pc),a4
    move.w d1,d0
    add.w d0,d0
    add.w d1,d0
    add.w d0,d0
    adda.w d0,a4
3:  move.w (a4)+,d4
    move.w (a2,d4.w),d4
    move.w (a4)+,d5
    add.w 2(a3,d5.w),d4
    move.w (a3,d5.w),d5
    add.w (a4)+,d5
    move.w d5,d6
    lsl.w #2,d6
    move.w (a0,d6.w),d0
    add.w d5,d0
    move.w d0,(a0)+
    add.w d3,d5
    move.w d5,(a0)+
    move.w (a1,d6.w),d0
    add.w d4,d0
    move.w d0,(a1)+
    add.w d2,d4
    move.w d4,(a1)+
    addq.w #1,d1
    bne.s 3b
4:  movem.l (sp)+,d2-d6/a2-a4
    rts

/* A pair of short refraction waves. Offset each side of the wake
   away from its centre, borrowing a thread of night from the inside.
   The order keeps all source rows intact until their last sample. */
    .macro ripple sign,row,dy,dx
    .if \dy
    move.w 2+4*(\sign)*(\row+\dy)(a0),d0
    addi.w #(\sign)*(\dy),d0
    move.w d0,2+4*(\sign)*(\row)(a0)
    .endif
    move.w 2+4*(\sign)*(\row+\dy)(a1),d0
    addi.w #(\sign)*(\dx),d0
    move.w d0,2+4*(\sign)*(\row)(a1)
    .if (\dx)/4
    addi.w #(\sign)*((\dx)/4),4*(\sign)*(\row)(a1)
    .endif
    .endm
    .macro fold sign
    lsl.w #2,d0
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    adda.w d0,a0
    adda.w d0,a1
    ripple \sign,1,2,-11
    ripple \sign,2,-2,-7
    ripple \sign,3,3,3
    ripple \sign,4,3,8
    ripple \sign,5,2,9
    ripple \sign,6,1,7
    ripple \sign,7,0,4
    ripple \sign,8,0,2
    ripple \sign,9,0,1
    ripple \sign,0,-3,14
    ripple \sign,-1,-3,10
    ripple \sign,-2,-2,7
    ripple \sign,-3,-1,4
    ripple \sign,-4,0,1
    ripple \sign,-5,0,-2
    ripple \sign,-6,0,-3
    ripple \sign,-7,0,-2
    ripple \sign,-8,0,-1
    .endm
    .globl halo_fold
halo_fold:
    move.w 14(sp),d0
    cmpi.w #9,d0
    blo 1f
    fold -1
1:  move.w 18(sp),d0
    cmpi.w #215,d0
    bhi 2f
    subq.w #1,d0
    fold 1
2:  rts
#endif
