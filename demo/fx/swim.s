    .section .text.swim,"ax"
    .globl koi_pose
/* Project two links per panel at eight positions, stepping in Q8.8.
   The first two words of a texture column hold min Y and range.
   Include the local ordinate in each cursor, so the copy loop has
   no branches, arithmetic or check for transparent runs. */
koi_pose:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    movem.l d2-d7/a2-a3,-(sp)
    movea.l 44(sp),a2
    lea 80(a1),a3
    move.w #128,d0
    moveq #0,d1
.Lpanel:
    move.w #200,d6
    move.w #-200,d7
    .rept 2
    move.w (a1)+,d2
    move.w (a1)+,d3
    .rept 4
    move.w d0,d4
    clr.b d4
    lsr.w #1,d4
    move.w d1,d5
    asr.w #8,d5
    sub.w d5,d4
    move.w d4,(a0)+
    add.w d5,d4
    add.w (a2,d4.w),d5
    cmp.w d5,d6
    ble.s 1f
    move.w d5,d6
1:  add.w 2(a2,d4.w),d5
    cmp.w d5,d7
    bge.s 2f
    move.w d5,d7
2:  add.w d2,d0
    add.w d3,d1
    .endr
    .endr
    move.w d6,(a0)+
    move.w d7,(a0)+
    cmpa.l a3,a1
    bne.w .Lpanel
    movem.l (sp)+,d2-d7/a2-a3
    rts

    .globl koi_blit
/* Skin eight adjacent pairs of pixels onto a chain of 16-pixel-wide
   sprites. Each cursor carries the projected texture column and the
   height difference between its joint and the group's bounding box. */
koi_blit:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    movem.l d2-d4/a2-a6,-(sp)
    move.w 48+2(sp),d2
1:  moveq #32,d4
    sub.w d2,d4
    bpl.s 2f
    moveq #0,d4
2:  lsl.w #3,d4
    movea.l 44(sp),a6
    moveq #1,d3
3:  move.w (a6)+,d0
    lea (a0,d0.w),a2
    move.w (a6)+,d0
    lea (a0,d0.w),a3
    move.w (a6)+,d0
    lea (a0,d0.w),a4
    move.w (a6)+,d0
    lea (a0,d0.w),a5
    jmp 4f(pc,d4.w)
4:
    .rept 32
    move.b (a2)+,(a1)+
    move.b (a3)+,(a1)+
    move.b (a4)+,(a1)+
    move.b (a5)+,(a1)+
    .endr
    dbra d3,3b
    lea 32(a0),a0
    subi.w #32,d2
    bgt 1b
    movem.l (sp)+,d2-d4/a2-a6
    rts

    .section .rodata.sanctum,"a"
    .balign 4
    .globl temple_data
temple_data:
    .incbin "demo/assets/sanctum.bin"

    .section .text.shimmer,"ax"
    .globl reef_lines
/* The water glint, far field and a near sea fan each have a separate
   horizontal phase. Nothing behind the thin top layer is stretched. */
reef_lines:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    moveq #0,d0
    move.w 14(sp),d0
    .rept 32
    move.w (a1)+,d1
    add.w d0,d1
    addq.l #2,a0
    move.w d1,(a0)+
    .endr
    .rept 128
    move.l d0,(a0)+
    .endr
    movea.l 20(sp),a1
    move.w 18(sp),d1
    .rept 64
    move.w d1,(a0)
    move.w d0,2(a0)
    add.w (a1)+,d1
    addq.l #4,a0
    .endr
    rts

    .section .text.shoal,"ax"
    .globl fish_school
/* Write the whole school straight into SAT order. d1 stays one
   packed link and size word. Match x=-16..319 at both edges. */
fish_school:
    movea.l 4(sp),a0
    move.w 10(sp),d1
    movem.l d2-d7/a2,-(sp)
    move.w 42(sp),d2
    move.w 46(sp),d3
    move.w 50(sp),d6
    move.w 54(sp),a2
    lea sin256,a1
    move.w d6,d4
    add.w d4,d4
    move.w d4,d5
    add.w d6,d5
    cmpi.w #-12,d2
    ble.w .Lmotes
    cmpi.w #440,d2
    bge.w .Lmotes
    ori.w #0x400,d1
    .set fry,0
    .rept 12
    moveq #0,d0
    move.b d4,d0
    add.w d0,d0
    move.w (a1,d0.w),d7
    asr.w #5,d7
    add.w d2,d7
    addi.w #(15-9*fry),d7
    cmpi.w #334,d7
    bhi.s 3f
    addi.w #113,d7
    moveq #0,d0
    move.b d5,d0
    add.w d0,d0
    move.w (a1,d0.w),d0
    asr.w #5,d0
    add.w d3,d0
    addi.w #(113+((fry*17)&31)),d0
    move.w d0,(a0)+
    addq.w #1,d1
    move.w d1,(a0)+
    move.w d6,d0
    addi.w #(fry*7),d0
    lsr.w #1,d0
    andi.w #6,d0
    addi.w #(0x8000+1444),d0
    move.w d0,(a0)+
    move.w d7,(a0)+
3:  addi.b #9,d4
    addi.b #53,d5
    .set fry,fry+1
    .endr
    andi.w #0x7f,d1
.Lmotes:
    move.w d6,d4
    add.w d4,d4
    move.w d6,d3
    neg.w d3
    move.w a2,d2
    neg.w d2
    .set mote,0
    .rept 20
    moveq #0,d0
    move.b d4,d0
    add.w d0,d0
    move.w (a1,d0.w),d7
    asr.w #4,d7
    add.w d2,d7
    andi.w #511,d7
    cmpi.w #22,d7
    bls.s 4f
    cmpi.w #350,d7
    bcc.s 4f
    addi.w #98,d7
    moveq #0,d0
    move.b d3,d0
    addi.w #115,d0
    move.w d0,(a0)+
    addq.w #1,d1
    move.w d1,(a0)+
    move.w d6,d0
    addi.w #(83*mote),d0
    .if (mote%3)
    lsr.w #4,d0
    andi.w #3,d0
    addi.w #(0xa000+1434),d0
    .else
    lsr.w #5,d0
    andi.w #3,d0
    addi.w #(0xa000+1440),d0
    .endif
    move.w d0,(a0)+
    move.w d7,(a0)+
4:  addi.b #83,d4
    addi.b #83,d3
    addi.w #581,d2
    .set mote,mote+1
    .endr
    move.w d1,d0
    movem.l (sp)+,d2-d7/a2
    rts

    .section .text.awaken,"ax"
    .globl refraction
/* A pressure wave, sampled by distance from the aperture. The outer
   8 rows are left alone so no off-plane samples enter the image. */
refraction:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    lea 370(a0),a0
    .set q,0
    .rept 84
    move.w (a1)+,d0
    move.w d0,q(a0)
    neg.w d0
    move.w d0,-4-q(a0)
    .set q,q+4
    .endr
    .rept 40
    move.w (a1)+,q(a0)
    .set q,q+4
    .endr
    rts
