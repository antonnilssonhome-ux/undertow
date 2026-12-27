/* The B key borrows the quiet echo on the second PSG tone channel.
   The Z80 does not touch the PSG. All writes here follow the normal packet.
   d0, d1, a0 and a1 are the only scratch registers in this IRQ tail. */
    .globl hand_perform
hand_perform:
    move.w 6(sp),d1
    move.w music_due,d0
    subq.w #1,d0
    btst #5,d1
    beq.s .released

    /* Four fingerings per eighth. For 0 <= t < 12288 the high product
       masked even is 2*floor(t/12). The low bits choose the fingering. */
    mulu.w #10923,d0
    swap d0
    andi.w #-2,d0
    add.w d0,d0
    andi.w #3,d1
    or.w d1,d0
    lea hand_chart,a1
    move.b (a1,d0.w),d1
    moveq #0,d0
    cmp.b hand_key,d1
    bne.s .attack
    move.b hand_age,d0
    cmpi.b #48,d0
    bcc.s .attack
    addq.w #1,d0
    cmpi.b #48,d0
    bne.s .play
    moveq #24,d0
    bra.s .play
.attack:
    move.b d1,hand_key
    moveq #0,d0
    bra.s .play

.released:
    /* Keep a sixteen-field delayed reflection before handing back. */
    move.b hand_age,d1
    cmpi.b #63,d1
    beq.s .restore
    cmpi.b #48,d1
    bcc.s .tail
    moveq #47,d1
.tail:
    moveq #0,d0
    move.b d1,d0
    addq.w #1,d0
    move.b hand_key,d1
.play:
    /* d1 combines three level bits and five note bits with a six-bit age.
       Both modulation tables run from that same clock. */
    move.b d0,hand_age
    lsl.w #6,d1
    or.w d0,d1
    move.w d1,d0
    andi.w #2047,d1
    add.w d1,d1
    lea hand_tone,a0
    lea (a0,d1.w),a0
    lea 0xc00011,a1
    move.b (a0)+,(a1)
    move.w d0,d1
    andi.w #63,d0
    move.b (a0),(a1)
    lsr.w #5,d1
    andi.w #448,d1
    or.w d1,d0
    lea hand_gain,a0
    move.b (a0,d0.w),(a1)
    rts

.restore:
    /* The original divider and level as they stand after this tick,
       including a PAL tick pair or an inaudible change of divider. */
    move.w d0,d1
    lsr.w #3,d1
    lea echo_page,a0
    move.b (a0,d1.w),d1
    andi.w #255,d1
    lsl.w #3,d1
    andi.w #7,d0
    or.w d1,d0
    lea echo_index,a0
    moveq #0,d1
    move.b (a0,d0.w),d1
    add.w d1,d1
    lea echo_state,a0
    move.w (a0,d1.w),d0
    move.w d0,d1
    lsr.w #4,d1
    andi.b #15,d1
    ori.b #0xa0,d1
    lea 0xc00011,a1
    move.b d1,(a1)
    move.w d0,d1
    lsr.w #8,d1
    move.b d1,(a1)
    andi.b #15,d0
    ori.b #0xb0,d0
    move.b d0,(a1)
    clr.b hand_key
    rts
