/* A5 and A6 belong to the line interrupt while this part is on screen.
   The previous line has already selected the next CRAM word. */
    .section .text.prism,"ax"
    .globl ink_start,ink_end,ink_reset
ink_start:
    move.w (a5)+,(a6)
    cmpa.l ink_tail.w,a5
    bcc.s 1f
    move.l #0xc01e0000,4(a6)
    rte
1:  move.w #0x8aff,4(a6)
    rte
ink_end:

ink_reset:
    movea.l scan_data,a5
    movea.l #0xc00000,a6
    lea 446(a5),a1
    move.l a1,ink_tail.w
    move.w #0x8a00,4(a6)
    move.l #0xc01e0000,4(a6)
    move.w (a5)+,(a6)
    move.l #0xc01e0000,4(a6)
    rts
    .section .bss.ink,"aw",@nobits
    .align 2
ink_tail:
    .space 4

    .section .rodata.glass,"a"
    .balign 4
    .globl prism_data
prism_data:
    .incbin "demo/assets/prism.bin"

    .section .text.scope,"ax"
    .globl glass_trace
/* Pack amplitude and phase into each index. A byte add wraps the phase
   within its 256-byte row. This leaves A5 and A6 free for the raster.
   The bias of each row is 48. Four components fit in one unsigned byte. */
glass_trace:
    movea.l 4(sp),a0
    .irp r,a3,a2,d7,d6,d5,d4,d3,d2
    move.l \r,-(sp)
    .endr
    movea.l 40(sp),a3
    movea.l 44(sp),a1
    movea.l 48(sp),a2
    moveq #0,d4
    moveq #31,d5
1:
    .rept 8
    move.l d4,(a0)+
    .endr
    dbra d5,1b
    lea -1024(a0),a0
    .macro level ph,op
    move.b 8+\op(a3),\ph
    lsl.w #8,\ph
    move.b (a1)+,\ph
    .endm
    level d0,0
    level d1,1
    level d2,2
    level d3,3
    movea.l 52(sp),a1
    move.b (a3)+,d5
    move.b (a3)+,d6
    moveq #63,d7
2:  moveq #0,d4
    move.b (a2,d0.w),d4
    add.b (a2,d1.w),d4
    add.b (a2,d2.w),d4
    add.b (a2,d3.w),d4
    lsr.w #3,d4
    add.w d4,d4
    move.w (a1,d4.w),d4
    move.b #0x57,(a0,d4.w)
    lea 64(a1),a1
    add.b d5,d0
    add.b d6,d1
    add.b (a3),d2
    add.b 1(a3),d3
    dbra d7,2b
    .irp r,d2,d3,d4,d5,d6,d7,a2,a3
    move.l (sp)+,\r
    .endr
    rts

#if LINK_TRENCH
    .section .text.sonar,"ax"
    .globl sonar_cast
/* X offsets for a pair of opposed traces. Same operators as the
   earpiece. Four one-byte frequency steps are half a scope sample. */
sonar_cast:
    movea.l 4(sp),a0
    movea.l 12(sp),a1
    movem.l d2-d7/a2-a4,-(sp)
    movea.l 44(sp),a3
    movea.l 52(sp),a2
    move.w 58(sp),d5
    move.w 62(sp),d6
    move.w 66(sp),d7
    level d0,0
    level d1,1
    level d2,2
    level d3,3
    lea 896(a0),a4
1:  move.b (a2,d0.w),d4
    add.b (a2,d1.w),d4
    add.b (a2,d2.w),d4
    add.b (a2,d3.w),d4
    subi.b #192,d4
    ext.w d4
    muls.w d5,d4
    asr.l #5,d4
    add.w d4,d6
    sub.w d4,d7
    move.w d6,(a0)+
    move.w d7,(a0)+
    sub.w d4,d6
    add.w d4,d7
    add.b (a3),d0
    add.b 1(a3),d1
    add.b 2(a3),d2
    add.b 3(a3),d3
    cmpa.l a4,a0
    bne.s 1b
    movem.l (sp)+,d2-d7/a2-a4
    rts
#endif
