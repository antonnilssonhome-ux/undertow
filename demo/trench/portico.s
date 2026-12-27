#if LINK_TEMPLE
    .section .rodata.portico,"a"
    .align 2
    .globl portico
portico:
    .incbin "portico.bin"
    .section .text.portico,"ax"
    .globl portico_scale
/* Point A0..A3 at the four horizontal samples of a vertical strip.
   The scaler generated in work RAM supplies their row displacements,
   stores to (A4)+, and returns with A4 on the next sprite column. */
portico_scale:
    movem.l d2-d5/a2-a6,-(sp)
    move.l 40(sp),d5
    movea.l 44(sp),a6
    movea.l 48(sp),a4
    move.w 54(sp),d4
    movea.l 56(sp),a5
    subq.w #1,d4
1:
    movem.w (a6)+,d0-d3
    movea.l d5,a0
    lea (a0,d3.w),a3
    lea (a0,d2.w),a2
    lea (a0,d1.w),a1
    adda.w d0,a0
    jsr (a5)
    dbra d4,1b
    movem.l (sp)+,d2-d5/a2-a6
    rts

    .globl portico_shaft
    .macro shade row,n
    lea (80*\row)(a0),a3
    move.b (a3,d0.w),(a2)+
    move.b (a3,d1.w),(a2)+
    move.b (a3,d2.w),(a2)+
    move.b (a3,d3.w),(a2)+
    .if \n-1
    move.l -4(a2),d5
    .rept \n-1
    move.l d5,(a2)+
    .endr
    .endif
    .endm
portico_shaft:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    movem.l d2-d5/a2-a3,-(sp)
    movea.l 36(sp),a2
    move.w 42(sp),d4
    subq.w #1,d4
3:
    movem.w (a1)+,d0-d3
    shade 0,1
    shade 1,1
    shade 2,3
    shade 3,2
    shade 4,7
    shade 5,6
    shade 6,7
    shade 7,5
    dbra d4,3b
    movem.l (sp)+,d2-d5/a2-a3
    rts
#endif
