    .section .text.polar,"ax"
    .globl polar_line
/* There is only one new Y value per pair of lines. Start on the
   appropriate parity, then change the reload after line one. */
polar_line:
    move.l d0,-(sp)
    moveq #0,d0
    move.b 0xc00008,d0
/* Enabling the counter can release a pending interrupt in blank.
   Leave the first visible vertical offset in place on that path. */
    cmpi.b #224,d0
    bcc.s 2f
    move.l a0,-(sp)
    movea.l scan_data,a0
    add.w d0,d0
    add.w d0,d0
    move.l #0x40000010,0xc00004
    move.l 4(a0,d0.w),0xc00000
    move.l (sp)+,a0
    cmpi.w #4,d0
    bne.s 1f
    move.w #0x8a01,0xc00004
/* The next reload is already running. Stop one pair before blank
   so a line-224 IRQ cannot arrive after the next frame is armed. */
1:  cmpi.w #880,d0
    bcs.s 2f
    move.w #0x8aff,0xc00004
2:  move.l (sp)+,d0
    rte

    .globl polar_cast
/* Each pair of screen samples already knows the register that holds
   its relative UV slope. All six bases move with the viewer. */
polar_cast:
    movea.l 4(sp),a0
    move.w 10(sp),d0
    lsl.w #7,d0
    movem.l a2-a6,-(sp)
    lea whirl_data+4096,a1
    adda.w d0,a1
    lea 16384(a1),a2
    lea 16384(a2),a3
    lea 16384(a3),a4
    lea 16384(a4),a5
    lea 16384(a5),a6
    .globl polar_image
polar_image:
    .incbin "demo/assets/polar.68k"
    movem.l (sp)+,a2-a6
    rts

    .section .rodata.whirl,"a"
    .balign 4
    .globl whirl_data
whirl_data:
    .incbin "demo/assets/whirl.bin"

#if LINK_MEDUSA
    .section .rodata.whorl,"a"
    .balign 2
    .globl whorl
whorl:
    .incbin "whorl.bin"

    .section .text.whorl,"ax"
    .globl polar_open
/* There is no instruction cache on the 68000. Retire a spiral band
   by replacing texture reads in the RAM loop with MOVE.W #0,(a0)+
   of the same size, then run that new loop on the next UV phase. */
polar_open:
    movea.l 12(sp),a1
    move.w 18(sp),d1
    subq.w #1,d1
    lea work+28672,a0
    move.l #0x30fc0000,d0
    move.l d2,-(sp)
1:  .rept 10
    move.w (a1)+,d2
    move.l d0,(a0,d2.w)
    .endr
    dbra d1,1b
    move.l (sp)+,d2
    movea.l 4(sp),a0
    move.w 10(sp),d0
    lsl.w #7,d0
    movem.l a2-a6,-(sp)
    lea whirl_data+4096,a1
    adda.w d0,a1
    lea 16384(a1),a2
    lea 16384(a2),a3
    lea 16384(a3),a4
    lea 16384(a4),a5
    lea 16384(a5),a6
    jsr work+28672
    movem.l (sp)+,a2-a6
    rts
#endif
