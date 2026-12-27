    .section .text.potential,"ax"
    .globl bloom_add
/* The largest possible sum in any byte is 252. The packed addition
   computes four independent endpoint contributions without carries. */
bloom_add:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    movem.l d2-d5,-(sp)
    .set row,0
    .rept 10
    movem.l (a0)+,d0-d5
    add.l d0,row+0(a1)
    add.l d1,row+4(a1)
    add.l d2,row+8(a1)
    add.l d3,row+12(a1)
    add.l d4,row+16(a1)
    add.l d5,row+20(a1)
    .set row,row+80
    .endr
    movem.l (sp)+,d2-d5
    rts

    .globl bloom_compose
/* One pair of horizontal edges describes a bilinear surface. The two
   lookup tables fold the four samples into a compact patch index. */
bloom_compose:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    movem.l d2-d7/a2-a6,-(sp)
    movea.l 56(sp),a2
    movea.l 60(sp),a3
    movea.l 64(sp),a4
    movea.l 68(sp),a6
    moveq #0,d5
    lea 80(a0),a5
    moveq #27,d7
1:  move.b (a6)+,d6
    .rept 8
    add.b d6,d6
    bcc.s 2f
    .rept 5
    move.w (a0)+,d0
    move.w (a5)+,d1
    move.w (a2,d0.w),d0
    add.w (a3,d1.w),d0
    move.w (a4,d0.w),(a1)+
    .endr
    bra.s 3f
2:  lea 10(a0),a0
    lea 10(a5),a5
    move.l d5,(a1)+
    move.l d5,(a1)+
    move.w d5,(a1)+
3:
    .endr
    lea 48(a1),a1
    dbra d7,1b

    movea.l 48(sp),a0
    lea 2400(a0),a0
    moveq #0,d0
    moveq #0,d1
    moveq #0,d2
    moveq #0,d3
    moveq #0,d4
    moveq #0,d5
    moveq #0,d6
    moveq #0,d7
    suba.l a1,a1
    suba.l a2,a2
    suba.l a3,a3
    suba.l a4,a4
    .rept 50
    movem.l d0-d7/a1-a4,-(a0)
    .endr
    movem.l (sp)+,d2-d7/a2-a6
    rts

    .section .rodata.bloom,"a"
    .balign 4
    .globl bloom_data
bloom_data:
#if LINK_OPTICS
    .incbin "bloom_link.bin"
#else
    .incbin "demo/assets/bloom.bin"
#endif
