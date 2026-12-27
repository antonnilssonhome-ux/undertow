    .section .rodata
    .align 2
    .globl ray_lift,ray_lit,ray_plasma,ray_foam,ray_surge
ray_lift:
    .incbin "ray_lift.bin"
#if !LINK_DAYBREAK
    .globl ray_sun
ray_sun:
    .incbin "ray_sun.bin"
    .globl ray_tide
ray_tide:
    .incbin "ray_tide.bin"
#endif
ray_lit:
    .incbin "ray_lit.bin"
    .globl ray_air
ray_air:
    .incbin "ray_air.bin"
ray_plasma:
    .incbin "ray_plasma.bin"
ray_foam:
    .incbin "ray_foam.bin"
ray_surge:
    .incbin "ray_surge.bin"

/* The ray and its reflection share the very same patterns. Reverse
   the visible map rows, invert tile Y and select a darker palette. */
    .text
    .globl ray_mirror
ray_mirror:
    movea.l 4(sp),a0
    lea 2048(a0),a1
    lea 1920(a0),a0
    move.l #0xf000f000,d0
    move.l d2,-(sp)
    moveq #11,d2
1:  .rept 20
      move.l (a0)+,d1
      eor.l d0,d1
      move.l d1,(a1)+
    .endr
    lea -208(a0),a0
    lea 48(a1),a1
    dbra d2,1b
    move.l (sp)+,d2
    rts

    .globl ray_charge
ray_charge:
    movea.l 4(sp),a0
    move.w 10(sp),d0
    lea ray_plasma,a1
    .rept 24
      move.w (a1)+,d1
      muls.w d0,d1
      add.w (a1)+,d1
      andi.w #255,d1
      addi.w #112,d1
      move.w d1,(a0)+
      move.l (a1)+,(a0)+
      move.w (a1)+,(a0)+
    .endr
    rts

/* The distant shore pans slowly. Upper streamers, ocean and the
   silhouette's reflection move with mutually independent phases. */
    .globl ray_ocean
ray_ocean:
    move.l d2,-(sp)
    movea.l 8(sp),a0
    move.w 14(sp),d0
    swap d0
    move.w 14(sp),d0
    moveq #0,d1
    move.b 19(sp),d1
    add.w d1,d1
    lea ray_water,a1
    adda.w d1,a1
    .rept 24
      move.l (a1)+,d2
      add.l d0,d2
      move.l d2,(a0)+
    .endr
    add.l #0x00100010,d0
    .rept 40
      move.l d0,(a0)+
    .endr
    sub.l #0x00100010,d0
    lea ray_water+2048,a1
    adda.w d1,a1
    .rept 48
      move.l (a1)+,d2
      add.l d0,d2
      move.l d2,(a0)+
    .endr
    lea ray_water+3072,a1
    adda.w d1,a1
    .rept 3
      .rept 16
        move.l (a1)+,d2
        add.l #0x03f003f0,d2
        move.l d2,(a0)+
      .endr
      lea 1024(a1),a1
    .endr
    move.l (sp)+,d2
    rts
