/* Console port and two-bar looper. One field is one subdivision.
   Save the player's fingering, so the repeat can follow the score's
   next chord. The same note drives the picture and the PSG lane. */
    .section .text.pad,"ax"
    .globl read_pad
read_pad:
    move.l d2,-(sp)
    lea 0xa10003,a0
    move.b #0,(a0)
    /* Give TH at least four NOPs of settling time on each half. */
    moveq #0,d0
    move.w buttons.w,d1
    not.w d1
    move.b (a0),d0
    move.b #0x40,(a0)
    add.b d0,d0
    add.b d0,d0
    andi.b #0xc0,d0
    move.b (a0),d2
    andi.b #0x3f,d2
    or.b d2,d0
    not.b d0
    move.w d0,buttons.w
    and.w d0,d1
    andi.b #0xdc,d1
    beq.s .sample
    bpl.s .transport
    moveq #3,d2
    and.w d0,d2
    beq.s .transport
    /* Up + Start captures the previous two bars. Down + Start
       releases and clears the take in six writes. */
    bclr #7,d1
    andi.w #1,d2
    move.w d2,riff_on.w
    bne.s .transport
    lea sounding.w,a1
    .rept 6
    move.l d2,(a1)+
    .endr
.transport:
    or.w d1,command.w
.sample:
    tst.w on_screen.w
    beq.w .rest
    move.w riff_head.w,d1
    move.w d1,d2
    addq.w #1,d2
    cmp.w riff_length.w,d2
    bcs.s 1f
    moveq #0,d2
1:  move.w d2,riff_head.w
    /* Dynamic bit numbers wrap at eight for a memory destination.
       One byte of note flags represents eight successive refreshes. */
    move.w d1,d2
    lsr.w #3,d2
    lea sounding.w,a0
    lea riff.w,a1
    btst #5,d0
    beq.s .listen
    andi.w #35,d0
    move.b d0,(a1,d1.w)
    bset d1,(a0,d2.w)
    bra.s .note
.listen:
    tst.w riff_on.w
    beq.s .erase
    btst d1,(a0,d2.w)
    beq.s .rest
    move.b (a1,d1.w),d0
.note:
    move.w d0,lead_input.w
    /* Level attacks in four steps and decays in sixteen. Slew the
       lens through eight intermediate positions on a pitch change. */
    move.w solo_level.w,d2
    addq.w #8,d2
    cmpi.w #32,d2
    bls.s 2f
    moveq #32,d2
2:  move.w d2,solo_level.w
    move.w solo_bend.w,d1
    cmpi.b #33,d0
    bne.s 3f
    cmpi.w #32,d1
    beq.s .done
    bra.s .raise
3:  cmpi.b #34,d0
    bne.s .return
    cmpi.w #-32,d1
    beq.s .done
    bra.s .lower
.erase:
    bclr d1,(a0,d2.w)
.rest:
    clr.w lead_input.w
    tst.w solo_level.w
    beq.s .done
    subq.w #2,solo_level.w
    move.w solo_bend.w,d1
.return:
    tst.w d1
    beq.s .done
    bmi.s .raise
.lower:
    subq.w #4,d1
    bra.s .bend
.raise:
    addq.w #4,d1
.bend:
    move.w d1,solo_bend.w
.done:
    move.l (sp)+,d2
    rts

    .section .bss.pad,"aw",@nobits
    .align 2
sounding:
    .space 24
riff:
    .space 192
