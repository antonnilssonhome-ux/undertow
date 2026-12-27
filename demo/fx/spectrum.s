    .section .text.spectrum,"ax"
    .globl gates_start,gates_end,gates_reset
gates_start:
    move.l (a5)+,(a6)
    move.w (a5)+,(a6)
    move.l #0x40000010,4(a6)
    move.l (a5)+,(a6)
    cmpa.l last.w,a5
    bcc.s 1f
    move.l #0xc01a0000,4(a6)
    rte
1:  move.w #0x8aff,4(a6)
    rte
gates_end:

gates_reset:
    movea.l scan_data,a5
    movea.l #0xc00000,a6
    lea 2230(a5),a1
    move.l a1,last.w
    move.w #0x8a00,4(a6)
    move.l #0xc01a0000,4(a6)
    move.l (a5)+,(a6)
    move.w (a5)+,(a6)
    move.l #0x40000010,4(a6)
    move.l (a5)+,(a6)
    move.l #0xc01a0000,4(a6)
    rts
    .section .bss.inks,"aw",@nobits
    .align 2
last: .space 4


    .section .rodata.glasswork,"a"
    .balign 4
    .globl gem
gem:
    .incbin "demo/assets/current.bin"

    .section .text.current,"ax"
    .globl current_draw
/* Integrate the helical phase in 8.8. A 64 x 256 quadrant table
   gives two projected edge lengths. Both faces share the same ridge
   before the optional shear separates them. The face length itself
   picks the scaled texture via VSRAM. No multiply in active display. */
current_draw:
    movem.l d2-d7/a2-a4,-(sp)
    move.l 40(sp),-(sp)
    jsr current_cue
    addq.l #4,sp
    tst.l d0
    beq .Lleave
    movea.l d0,a1
    movea.l (a1),a0
    movea.l 8(a1),a2
    movea.l 12(a1),a3
    movea.l 16(a1),a4
    move.w 20(a1),d0
    move.w 22(a1),d1
    move.w 24(a1),d3
    moveq #0,d2
    .macro facet split
    .rept 8
    move.l (a2)+,(a0)+
    move.w (a2)+,(a0)+
    .if \split
    move.w 12(a4),d4
    addq.l #4,a4
    .else
    move.w (a4)+,d4
    add.w d0,d4
    add.w d1,d0
    lsr.w #6,d4
    andi.w #1020,d4
    add.w (a4)+,d4
    .endif
    move.w (a3,d4.w),d5
    move.w 2(a3,d4.w),d6
    move.w d5,d4
    sub.w d6,d4
    move.w (a4)+,d7
    .if \split
    sub.w d2,d7
    add.w d7,d5
    add.w d7,d6
    .else
    /* A metal band on both sides at once leaves the line without
       highlights. Wrap it around the receding side, so the broader
       face can still catch every level of light. */
    beq.s 5f
    tst.w d4
    bpl.s 4f
    add.w d7,d5
    bra.s 5f
4:  add.w d7,d6
5:  sub.w d2,d5
    sub.w d2,d6
    .endif
    addq.w #1,d2
    asr.w #1,d4
    subi.w #96,d4
    add.w (a4)+,d4
    .if \split
    move.w (a4),d7
    sub.w (a4,d3.w),d7
    addq.l #2,a4
    add.w d1,d7
    sub.w d7,d4
    move.w d4,(a1)+
    add.w d7,d7
    add.w d7,d4
    move.w d4,(a1)+
    move.w (a4)+,d7
    eor.w d7,d5
    eori.w #256,d7
    eor.w d7,d6
    addq.l #2,a4
    .else
    move.w d4,(a1)+
    move.w d4,(a1)+
    addq.l #6,a4
    .endif
    move.w d5,(a0)+
    move.w d6,(a0)+
    .endr
    .endm
    tst.w d3
    bne .Ldivide
    movea.l 4(a1),a1
1:  facet 0
    cmpi.w #224,d2
    bne.w 1b
    bra .Lleave
.Ldivide:
    move.w 26(a1),d1
    movea.l 4(a1),a1
2:  facet 1
    cmpi.w #224,d2
    bne.w 2b
.Lleave:
    /* Short instructions bound horizontal interrupt latency. */
    .irp r,d2,d3,d4,d5,d6,d7,a2,a3,a4
    move.l (sp)+,\r
    .endr
    rts
