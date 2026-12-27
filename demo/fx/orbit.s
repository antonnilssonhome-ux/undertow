    .section .text.orbit,"ax"
#if LINK_CODA
    .globl orbit_scale
/* X offsets and row offsets are evaluated once per size on the 68000.
   One sampler feeds the two wings. Emit adjacent destination pixels
   together and walk each VDP sprite column from top to bottom. */
orbit_scale:
    movea.l 4(sp),a1
    movea.l 8(sp),a0
    move.w 18(sp),d1
    movem.l d2-d5/a2-a5,-(sp)
    movea.l 44(sp),a2
    lea 80(a2),a5
    move.w d1,d5
    move.w d1,d3
    subq.w #1,d3
    moveq #31,d4
    cmpi.w #5,d5
    beq.s .Lcol
    move.w d1,d4
    lsl.w #3,d4
    subq.w #1,d4
.Lcol:
    movea.l a5,a3
    move.w d4,d2
.Lrow:
    move.w (a3)+,d0
    cmpi.w #40*42,d0
    beq.s .Lpad
    movea.l a0,a4
    adda.w d0,a4
    .set sample,0
    .rept 4
        move.w sample(a2),d0
        move.b (a4,d0.w),d1
        lsl.b #4,d1
        move.w sample+2(a2),d0
        or.b (a4,d0.w),d1
        move.b d1,(a1)+
        .set sample,sample+4
    .endr
.Lnext:
    dbra d2,.Lrow
    lea 16(a2),a2
    dbra d3,.Lcol
    cmpi.w #5,d5
    bne.s .Lexit
    /* A fifth row only contains the centre tile of the tail. */
    lea -80(a2),a2
    lea 64(a5),a3
    moveq #0,d3
    moveq #0,d5
    moveq #7,d2
    bra.w .Lrow
.Lexit:
    movem.l (sp)+,d2-d5/a2-a5
    rts
.Lpad:
    clr.l (a1)+
    bra.s .Lnext
#endif

    .globl world_sample
/* One changing longitude for the entire rotating sphere. ARRANGE six
   bases so signed word distances reach any part of the paired atlas.
   A call writes only the tiles that can be seen through the aperture. */
world_sample:
    movea.l 4(sp),a1
    movem.l a2-a6,-(sp)
    moveq #0,d0
    move.w 30(sp),d0
    lea geography+32768,a0
    adda.l d0,a0
    movea.l a0,a2
    adda.l #65536,a2
    movea.l a2,a3
    adda.l #65536,a3
    movea.l a3,a4
    adda.l #65536,a4
    movea.l a4,a5
    adda.l #65536,a5
    movea.l a5,a6
    adda.l #65536,a6
    moveq #0,d0
    .incbin "demo/assets/geography.68k"
    movem.l (sp)+,a2-a6
    rts
    .section .rodata.orbit,"a"
    .balign 4
    .globl orbit,geography
orbit:
    .incbin "demo/assets/orbit.bin"
    .balign 4
geography:
    .incbin "demo/assets/geography.tex"
