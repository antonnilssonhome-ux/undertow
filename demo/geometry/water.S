    .section .rodata
    .align 2
    .globl ray_city,ray_water
ray_city:
    .incbin "ray_city.bin"
ray_water:
    .incbin "ray_water.bin"
    .globl ray_sprites
ray_sprites:
    .incbin "ray_sprites.bin"
    .globl ray_shade
ray_shade:
    .incbin "ray_shade.bin"
    .globl ray_grades
ray_grades:
    .incbin "ray_grades.bin"
    .globl ray_chord
ray_chord:
    .incbin "ray_chord.bin"
ray_specks:
    .incbin "ray_specks.bin"

/* The underwater horizon divides the line-scroll texture into the surface,
   the city and a reflection. Keep the joins tied to world Y as the camera
   moves. Packed pairs make it cheap to animate every scanline at 60 Hz. */
    .text
    .globl ray_scroll
ray_scroll:
    move.l d2,-(sp)
    movea.l 8(sp),a0
    move.w 14(sp),d0
    swap d0
    move.w 14(sp),d0
    moveq #0,d1
    move.b 23(sp),d1
    add.w d1,d1
    lea ray_water+1024,a1
    adda.w d1,a1
    move.w 18(sp),d1
    /* A one-line camera step leaves an odd row in each outer band.
       Peel it off before the paired writes. The city stays 168 rows. */
    btst #0,d1
    beq.s .top_even
    move.w (a1)+,d2
    add.w d0,d2
    move.w d2,(a0)+
    addq.w #1,d1
.top_even:
    lsr.w #1,d1
    mulu.w #6,d1
    jmp 1f(pc,d1.w)
1:  .rept 16
      move.l (a1)+,d2
      add.l d0,d2
      move.l d2,(a0)+
    .endr
    moveq #0,d1
    move.b 23(sp),d1
    lsr.w #1,d1
    add.w d1,d1
    lea ray_water,a1
    adda.w d1,a1
    /* The city, 84 pairs. */
    movem.l d3-d7/a2-a3,-(sp)
    .rept 12
      movem.l (a1)+,d1-d7
      add.l d0,d1
      add.l d0,d2
      add.l d0,d3
      add.l d0,d4
      add.l d0,d5
      add.l d0,d6
      add.l d0,d7
      movem.l d1-d7,(a0)
      lea 28(a0),a0
    .endr
    movem.l (sp)+,d3-d7/a2-a3
    moveq #0,d1
    move.b 23(sp),d1
    add.w d1,d1
    lea ray_water+2048,a1
    adda.w d1,a1
    moveq #32,d1
    sub.w 18(sp),d1
    btst #0,d1
    beq.s .floor_even
    move.w (a1)+,d2
    add.w d0,d2
    move.w d2,(a0)+
    addq.w #1,d1
.floor_even:
    lsr.w #1,d1
    mulu.w #6,d1
    jmp 2f(pc,d1.w)
2:  .rept 28
      move.l (a1)+,d2
      add.l d0,d2
      move.l d2,(a0)+
    .endr
    move.l (sp)+,d2
    rts

/* Translucent sea snow. Every mote has a different bearing and phase,
   multiplied by a common perspective radius curve on the 68000. */
    .globl ray_motes
ray_motes:
    movem.l d2-d7/a2-a3,-(sp)
    movea.l 36(sp),a0
    lea ray_specks,a1
    lea 240(a1),a2
    lea 512(a2),a3
    move.w 42(sp),d7
    add.w d7,d7
    move.w 46(sp),d6
    moveq #23,d5
1:  move.w (a1)+,d0
    add.w d7,d0
    andi.w #510,d0
    move.w (a2,d0.w),d1
    move.w d1,d2
    muls.w (a1)+,d1
    muls.w (a1)+,d2
    swap d1
    swap d2
    addi.w #236,d1
    addi.w #284,d2
    move.w (a1)+,d3
    cmp.w d6,d0
    bhs.s 2f
    move.w d1,(a0)+
    move.w d3,(a0)+
    move.w (a3,d0.w),(a0)+
    addq.l #2,a1
    move.w d2,(a0)+
    dbra d5,1b
    bra.s 3f
2:  subq.w #4,d1
    subq.w #4,d2
    ori.w #0x500,d3
    move.w d1,(a0)+
    move.w d3,(a0)+
    move.w (a1)+,(a0)+
    move.w d2,(a0)+
    dbra d5,1b
3:  movem.l (sp)+,d2-d7/a2-a3
    rts

/* ray_motes_pair(const Sprite *before, Sprite *between, Sprite *dst, tick, cut, gap)
   The same snow two refreshes ahead, and the one in between halfway from
   the picture before. GAP is how far the clock has come since then. A mote
   that starts over or changes size meanwhile holds still in between. */
    .globl ray_motes_pair
ray_motes_pair:
    movem.l d2-d7/a2-a6,-(sp)
    movem.l 48(sp),a0/a4/a5
    lea ray_specks,a1
    lea 240(a1),a2
    lea 512(a2),a3
    move.w 62(sp),d7
    add.w d7,d7
    move.w 66(sp),d6
    move.w 70(sp),d5
    add.w d5,d5
    movea.w d5,a6
    moveq #23,d5
1:  move.w (a1)+,d0
    add.w d7,d0
    andi.w #510,d0
    move.w (a2,d0.w),d1
    move.w d1,d2
    muls.w (a1)+,d1
    muls.w (a1)+,d2
    swap d1
    swap d2
    addi.w #236,d1
    addi.w #284,d2
    move.w (a1)+,d3
    cmp.w d6,d0
    bhs.s 2f
    addq.l #2,a1
    move.w (a3,d0.w),d4
    bra.s 3f
2:  subq.w #4,d1
    subq.w #4,d2
    ori.w #0x500,d3
    move.w (a1)+,d4
3:  move.w d1,(a5)+
    move.w d3,(a5)+
    move.w d4,(a5)+
    move.w d2,(a5)+
    cmpa.w d0,a6
    bhi.s 4f
    move.b 2(a0),d0
    lsl.w #8,d0
    eor.w d3,d0
    andi.w #0x500,d0
    bne.s 4f
    add.w (a0),d1
    addq.l #6,a0
    add.w (a0)+,d2
    asr.w #1,d1
    asr.w #1,d2
    move.w d1,(a4)+
    move.w d3,(a4)+
    move.w d4,(a4)+
    move.w d2,(a4)+
    dbra d5,1b
    bra.s 5f
4:  move.l (a0)+,(a4)+
    move.l (a0)+,(a4)+
    dbra d5,1b
5:  movem.l (sp)+,d2-d7/a2-a6
    rts
