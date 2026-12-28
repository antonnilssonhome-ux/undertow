/* UNDERTOW. Cold boot and console reset follow the same path. */
    .section .vectors,"ax"
    .globl reset
    .long 0x01000000,reset,bus_error,address_error
    .rept 20
    .long exception
    .endr
    .long null_irq,null_irq,null_irq,null_irq,hint_vector,null_irq,vblank,null_irq
    .rept 32
    .long exception
    .endr
    .incbin "header.bin"
    .org 0x200
reset:
    move.w #0x2700,sr
    move.w #0x100,0xa11100
    move.w #0x100,0xa11200
    move.b 0xa10001,d0
    andi.b #15,d0
    beq.s 1f
    move.l #0x53454741,0xa14000
1:  btst #0,0xa11100
    bne.s 1b
    move.w #0,0xa11200
    /* A console reset can leave the VDP finishing a transfer. */
4:  move.w 0xc00004,d0
    btst #1,d0
    bne.s 4b
    move.l #0x80048114,0xc00004
    move.b #0x9f,0xc00011
    move.b #0xbf,0xc00011
    move.b #0xdf,0xc00011
    move.b #0xff,0xc00011
    move.b #0x40,0xa10009
    move.b #0x40,0xa10003
    movea.l #0xffff0000,a0
    moveq #0,d0
    move.w #16383,d1
2:  move.l d0,(a0)+
    dbra d1,2b
    lea _init_src,a0
    lea _init_start,a1
    lea _init_end,a2
    bra.s 4f
3:  move.l (a0)+,(a1)+
4:  cmpa.l a2,a1
    bne.s 3b
    move.w #0x4ef9,hint_vector
    move.l #null_irq,hint_vector+2
    jsr run_show
exception:
    moveq #4,d0
    bra.s halt
bus_error:
    moveq #2,d0
    bra.s halt
address_error:
    moveq #3,d0
halt:
    move.w #0x2700,sr
    move.w d0,fault
    move.l sp,fault+2
1:  stop #0x2700
    bra.s 1b
vblank:
    movem.l d0-d1/a0-a1,-(sp)
    jsr tick_irq
    movem.l (sp)+,d0-d1/a0-a1
    .globl null_irq
null_irq:
    rte

    .text
    .globl send_dma
/* Packet layout: six register writes, one command. The triggering word
   must come directly from memory. Count in packets, never in words. */
send_dma:
    movea.l 4(sp),a0
    move.w 10(sp),d0
    lea 0xc00004,a1
    bra.s 2f
1:  move.l (a0)+,(a1)
    move.l (a0)+,(a1)
    move.l (a0)+,(a1)
    move.w (a0)+,(a1)
    move.w (a0)+,(a1)
2:  dbra d0,1b
    move.w #0x8f02,(a1)
    rts

/* Queue one transfer. The upper byte of every register word in both
   lists is constant, so two MOVEPs lay all five numbers between them.
   Anything unusual (setup, a full list, an odd address or a crossing of
   a 128 KiB bank) goes to the general routine in engine.c instead.
   outgoing points at a full list whenever the quick path is closed. */
    .macro enqueue slow
      movea.l outgoing,a0
      cmpi.w #48,(a0)
      bhs.w \slow
      move.l 8(sp),d1
      lsr.l #1,d1
      bcs.w \slow
      move.w 14(sp),d0
      beq.w \slow
      lsr.w #1,d0
      bcs.w \slow
      movea.w d1,a1
      add.w d0,d1
      bcs.w \slow
      move.w a1,d1
      bclr #23,d1
      movea.l 4(a0),a1
      addq.w #1,(a0)
      movep.l d1,5(a1)
      movep.w d0,3(a1)
      add.w d0,d0
      add.w d0,2(a0)
      moveq #16,d0
      add.l a1,d0
      move.l d0,4(a0)
      move.w 6(sp),d0
    .endm
    .globl vram,vram_step,cram,vsram
vram:
    enqueue vram_any
    move.w #0x8f02,(a1)
1:  move.w d0,d1
    andi.w #0x3fff,d0
    ori.w #0x4000,d0
    move.w d0,12(a1)
    rol.w #2,d1
    andi.w #3,d1
    ori.w #0x80,d1
    move.w d1,14(a1)
    rts
vram_step:
    enqueue vram_step_any
    move.w 18(sp),d1
    ori.w #0x8f00,d1
    move.w d1,(a1)
    bra.s 1b
cram:
    tst.w prime
    bne.w cram_any
    enqueue cram_any
    move.w #0x8f02,(a1)
    ori.w #0xc000,d0
    move.w d0,12(a1)
    move.w #0x80,14(a1)
    rts
vsram:
    enqueue vsram_any
    move.w #0x8f02,(a1)
    ori.w #0x4000,d0
    move.w d0,12(a1)
    move.w #0x90,14(a1)
    rts

    .globl memcpy,memset
/* Every buffer fits in 64 KiB. Odd addresses are legal for the byte path. */
memcpy:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    move.l a0,d0
    move.l a1,d1
    or.l d0,d1
    btst #0,d1
    bne.s 3f
    move.w 14(sp),d1
    lsr.w #2,d1
    bra.s 2f
1:  move.l (a1)+,(a0)+
2:  dbra d1,1b
    moveq #3,d1
    and.w 14(sp),d1
    bra.s 5f
3:  move.w 14(sp),d1
    bra.s 5f
4:  move.b (a1)+,(a0)+
5:  dbra d1,4b
    rts
memset:
    movea.l 4(sp),a0
    move.l a0,d0
    btst #0,d0
    bne.s 3f
    moveq #0,d0
    move.b 11(sp),d0
    move.w d0,d1
    lsl.w #8,d1
    or.w d1,d0
    move.w d0,d1
    swap d0
    move.w d1,d0
    move.w 14(sp),d1
    lsr.w #2,d1
    bra.s 2f
1:  move.l d0,(a0)+
2:  dbra d1,1b
    moveq #3,d1
    and.w 14(sp),d1
    bra.s 5f
3:  move.w 14(sp),d1
    move.b 11(sp),d0
    bra.s 5f
4:  move.b d0,(a0)+
5:  dbra d1,4b
    move.l 4(sp),d0
    rts
    .bss
    .align 2
    .globl hint_vector,fault
hint_vector:
    .space 48
fault:
    .space 6
