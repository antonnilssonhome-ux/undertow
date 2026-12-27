/* Per-line map coordinates. Each pair of scroll values has a distinct
   owner. The H interrupt samples the current line rather than walking a
   pointer that could slip by one line after an unscheduled long opcode. */
    .section .text.line_irq,"ax"
    .globl line_irq
line_irq:
    move.l d0,-(sp)
    moveq #0,d0
    move.b 0xc00008,d0
    move.l a0,-(sp)
    movea.l scan_data,a0
    add.w d0,d0
    add.w d0,d0
    move.l #0x40000010,0xc00004
    move.l 4(a0,d0.w),0xc00000
    move.l (sp)+,a0
    cmpi.w #884,d0
    bcs.s 1f
    move.w #0x8aff,0xc00004
1:  move.l (sp)+,d0
    rte

    .globl line_reset
line_reset:
    movea.l scan_data,a0
    move.w #0x8a00,0xc00004
    move.l #0x40000010,0xc00004
    move.l (a0),0xc00000
    rts

    .section .rodata.root,"a"
    .balign 4
    .globl root8
root8:
    .incbin "demo/assets/radius.lut"

    .section .text.shell,"ax"
#if LINK_SIREN
    .globl iris_lines
/* The same chord recurrence with a twice-as-fast vertical coordinate.
   The rear plane translates without distortion towards the new shot. */
iris_lines:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    move.l 12(sp),d0
    move.l 16(sp),d1
    movem.l d2-d6/a2,-(sp)
    move.l 44(sp),d4
    move.w 50(sp),d5
    lea root8,a2
    moveq #0,d3
    moveq #27,d6
1:
    .rept 8
    moveq #0,d2
    tst.l d0
    bmi.s 2f
    move.b (a2,d0.l),d2
2:  sub.w d3,d2
    move.w d2,(a0)+
    move.w d5,(a0)+
    move.l d4,(a1)+
    addq.w #1,d3
    add.l d1,d0
    subq.l #8,d1
    .endr
    dbra d6,1b
    movem.l (sp)+,d2-d6/a2
    rts
#endif
    .globl arc_lines
/* ring(t) = R^2 - (y-C)^2. The first difference falls by two every
   scanline, so this is one addition per line and one table lookup.
   Root gives the half chord length and therefore the texture row. */
arc_lines:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    move.l 12(sp),d0
    move.l 16(sp),d1
    movem.l d2-d7/a2-a3,-(sp)
    move.w 54(sp),d4
    move.w 58(sp),d5
    /* Put the fraction at the top of a word. X then advances the
       integer displacement directly, including negative slopes. */
    move.w d4,d6
    move.w d5,d7
    lsl.w #8,d6
    lsl.w #8,d7
    add.w d6,d6
    add.w d7,d7
    asr.w #7,d4
    asr.w #7,d5
    lea root8,a2
    lea 896(a0),a3
    moveq #0,d3
1:
    .set patch,0
    .rept 8
    moveq #0,d2
    tst.l d0
    bmi.s 2f
    move.b (a2,d0.l),d2
2:  sub.w d3,d2
    move.w d2,patch(a0)
    move.w d5,patch(a1)
    add.w d6,d7
    addx.w d4,d5
    addq.w #1,d3
    add.l d1,d0
    subq.l #2,d1
    .set patch,patch+4
    .endr
    lea 32(a0),a0
    lea 32(a1),a1
    cmpa.l a3,a0
    blo 1b
    movem.l (sp)+,d2-d7/a2-a3
    rts

    .globl sea_lines
/* Upper part uses the night panorama. The sea rows pick their phase by
   inverse distance, their shift by integrating the camera bend. */
#if LINK_FLIGHT
    .globl halo_sea
halo_sea:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    addq.l #2,a0
    addq.l #2,a1
    move.w 14(sp),d0
    move.w 18(sp),d1
    movem.l d2-d7/a2,-(sp)
    move.w #128,d2
    sub.w d0,d2
    move.w 70(sp),d3
    sub.w d0,d3
    sub.w 74(sp),d0
    bra.s .sea_entry
#endif
sea_lines:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    addq.l #2,a0
    addq.l #2,a1
    move.w 14(sp),d0
    move.w 18(sp),d1
    movem.l d2-d7/a2,-(sp)
    move.w #128,d2
    sub.w d0,d2
    move.w 70(sp),d3
    sub.w d0,d3
.sea_entry:
    subq.w #1,d0
1:  move.w d2,(a0)
    move.w d1,(a1)
    addq.l #4,a0
    addq.l #4,a1
    dbra d0,1b
    /* A 16.16 second difference keeps a gradual bend continuous at
       the near edge. SWAP extracts the integer shift once per row. */
    move.l 48(sp),d4
    move.l 52(sp),d5
    move.l 56(sp),d6
    move.w 62(sp),d7
    movea.l 64(sp),a2
    tst.w d3
    bmi.s 4f
2:  move.w (a2)+,d0
    sub.w d7,d0
    andi.w #256,d0
    add.w d2,d0
    move.w d0,(a0)
    addq.l #4,a0
    move.l d4,d1
    swap d1
    move.w d1,(a1)
    addq.l #4,a1
    add.l d5,d4
    add.l d6,d5
    dbra d3,2b
4:
    movem.l (sp)+,d2-d7/a2
    rts

    .globl fly_reflect
/* Erase the road from the bottom edge toward the vanishing point by
   reflecting the sky. Each move still samples the original top bank. */
fly_reflect:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    movem.l d2-d5/a2,-(sp)
    move.w 34(sp),d0
    move.w 38(sp),d1
    move.w 42(sp),d2
    movea.l 44(sp),a2
    move.w 50(sp),d5
    subq.w #1,d0
1:  move.w d1,(a0)
    subq.w #2,d1
    move.w (a2),d3
    asr.w d5,d3
    add.w d2,d3
    move.w d3,(a1)
    addq.l #4,a0
    addq.l #4,a1
    addq.l #8,a2
    dbra d0,1b
    movem.l (sp)+,d2-d5/a2
    rts

#if LINK_GEOMETRY || LINK_FLIGHT
#include "waterline.inc"
    .section .text.inlet,"ax"
    .globl flight_irq,flight_reset
/* A copy of this handler lives beside each vertical scroll table.
   The V counter supplies the index and PC supplies the table base.
   No address register needs saving or reloading on a visible line. */
    .macro fly_code sunset
    move.w d0,-(sp)
    clr.w d0
    move.b 0xc00008,d0
    cmpi.b #221,d0
    bcs.s 1f
    move.w #0x8aff,0xc00004
1:
    add.w d0,d0
    add.w d0,d0
    move.l #0x40000010,0xc00004
    move.l 2f+4(pc,d0.w),0xc00000
    .if \sunset
    cmp.w 2f-2(pc),d0
    bne.s 1f
    waterline
1:
    .endif
    move.w (sp)+,d0
    rte
    .space 160-(.-0b)
2:
    .endm
#if LINK_FLIGHT
    .globl halo_irq
halo_irq:
0:  fly_code 1
#endif
flight_irq:
0:  fly_code 0
flight_reset:
    movea.l scan_data,a0
    lea -160(a0),a1
    move.l a1,hint_vector+2
    move.w #0x8a00,0xc00004
    move.l #0x40000010,0xc00004
    move.l (a0),0xc00000
    rts
#endif

#if LINK_GEOMETRY || LINK_FLIGHT

    .globl inlet_arc
/* The last ring is near the middle of the picture. Walk away from
   its centre in both directions. Each root supplies two scanlines.
   The guard area catches at most 25 projected lines above the frame. */
inlet_arc:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    move.l 12(sp),d0
    move.w 18(sp),d1
    movem.l d2-d5/a2-a3,-(sp)
    move.w d1,d2
    lsl.w #2,d1
    adda.w d1,a0
    movea.l a0,a3
    lea root8,a2
    moveq #1,d1
    moveq #24,d4
1:  .set pos,0
    .rept 5
    moveq #0,d3
    tst.l d0
    bmi.s 2f
    move.b (a2,d0.l),d3
2:  sub.w d2,d3
    move.w d3,-pos(a0)
    sub.w d1,d3
    addq.w #1,d3
    move.w d3,pos(a3)
    subq.w #1,d2
    sub.l d1,d0
    addq.l #2,d1
    .set pos,pos+4
    .endr
    lea -20(a0),a0
    lea 20(a3),a3
    dbra d4,1b
    move.w 46(sp),d0
    move.w 50(sp),d1
    move.w d0,d2
    move.w d1,d3
    lsl.w #8,d2
    lsl.w #8,d3
    add.w d2,d2
    add.w d3,d3
    asr.w #7,d0
    asr.w #7,d1
    moveq #13,d4
1:  .set pos,0
    .rept 16
    move.w d1,pos(a1)
    add.w d2,d3
    addx.w d0,d1
    .set pos,pos+4
    .endr
    lea 64(a1),a1
    dbra d4,1b
    movem.l (sp)+,d2-d5/a2-a3
    rts
#endif

#if LINK_GEOMETRY
    .globl inlet_lines
/* The gate now sits in front of one map containing both the sky and
   the city. Both line buffers get the same vertical offset. The lower
   rows keep moving until they meet the underwater current. */
inlet_lines:
    movea.l 4(sp),a0
    moveq #27,d0
1:  .set pos,2
    .rept 8
    move.w #12,pos(a0)
    .set pos,pos+4
    .endr
    lea 32(a0),a0
    dbra d0,1b
2:  movea.l 8(sp),a1
    move.w 14(sp),d0
    movea.l 16(sp),a0
    move.l d2,-(sp)
    moveq #9,d2
3:  .set pos,2
    .rept 10
    move.w d0,pos(a1)
    .set pos,pos+4
    .endr
    lea 40(a1),a1
    dbra d2,3b
    moveq #30,d2
4:  .set pos,0
    .rept 4
    move.w pos*8(a0),d1
    asr.w #5,d1
    add.w d0,d1
    move.w d1,pos*4+2(a1)
    .set pos,pos+1
    .endr
    lea 32(a0),a0
    lea 16(a1),a1
    dbra d2,4b
    move.l (sp)+,d2
    rts

    .globl inlet_current
/* The underwater current starts running inside the gate before its
   metal has crossed the frame. Interleave it directly into Flight's
   horizontal table, with a 12-pixel offset from the world origin. */
inlet_current:
    movea.l 4(sp),a1
    move.w 10(sp),d0
    movem.l d2-d3,-(sp)
    move.w 22(sp),d2
    lea ray_water+1024,a0
    adda.w d2,a0
    adda.w d2,a0
    .macro flow count,reps
    moveq #(\reps-1),d3
1:  .set pos,2
    .rept \count
    move.w (a0)+,d1
    add.w d0,d1
    move.w d1,pos(a1)
    .set pos,pos+4
    .endr
    lea (4*\count)(a1),a1
    dbra d3,1b
    .endm
    flow 10,2
    lea ray_water,a0
    /* Preserve the city offsets used to fit whole tiles under the rim.
       The exposed surface and floor above and below move independently. */
    move.w d2,d1
    add.w d2,d1
    add.w d2,d1
    andi.w #254,d1
    adda.w d1,a0
    flow 12,14
    lea ray_water+2048,a0
    adda.w d2,a0
    adda.w d2,a0
    flow 12,3
    movem.l (sp)+,d2-d3
    rts

/* Minimum half-width of the window in whole cells. The cross section
   in flight.py requires the first multiple of four strictly greater
   than sqrt((w*w-520)/1.59). One cell adds four pixels on each side. */
inlet_width:
    .byte 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
    .byte 0,0,0,0,0,0,0,4,8,12,12,12,16,16,16,20
    .byte 20,20,24,24,24,24,28,28,28,28,28,32,32,32,32,36
    .byte 36,36,36,40,40,40,40,40,44,44,44,44,48,48,48,48
    .byte 48,52,52,52,52,52,56,56,56,56,56,60,60,60,60,60
    .byte 64,64,64,64,68,68,68,68,68,72,72,72,72,72,76,76
    .byte 76,76,76,80,80,80,80,80,84,84,84,84,84,88,88,88
    .byte 88,88,92,92,92,92,92,96,96,96,96,96,100,100,100,100

/* Splice in only the newly exposed cells. The gate's vertical scroll
   plus Y gives its projected half chord. For the broad middle of the
   ring, 7/8 of that length puts the seam in the metal. Near each pole
   the chord changes quickly. Test the strip's endpoints and centre
   to put the two map edges inside the rim on all eight scanlines. */
    .globl inlet_widen
inlet_widen:
    movem.l d2-d7/a2-a6,-(sp)
    movea.l 48(sp),a2
    movea.l 52(sp),a3
    movea.l 56(sp),a4
    movea.l 60(sp),a5
    movea.l 64(sp),a6
    moveq #0,d0
    moveq #0,d7
    move.w #128,d6
1:  move.w (a5),d1
    add.w d0,d1
    cmpi.w #95,d1
    bhs.s .broad
    cmpi.w #60,d1
    blo.s .near_pole
    cmpi.w #28,d0
    blo.s .near_pole
    cmpi.w #184,d0
    bhi.s .near_pole
.broad:
    move.w d1,d2
    lsr.w #3,d2
    sub.w d2,d1
    move.w (a6),d2
    sub.w 2(a6),d2
    addi.w #260,d2
    bra .cell_range
.near_pole:
    move.w d1,d2
    move.w d1,d3
    tst.w d0
    beq.s .right_sample
    cmpi.w #223,d0
    bne.s .full_sample
    move.w -12(a5),d2
    add.w d0,d2
    subq.w #3,d2
    bra.s .bounds
.full_sample:
    move.w -16(a5),d2
    add.w d0,d2
    subq.w #4,d2
.right_sample:
    move.w 12(a5),d3
    add.w d0,d3
    addq.w #3,d3
.bounds:
    cmp.w d2,d3
    bhs.s .max
    exg d2,d3
.max:
    cmp.w d1,d3
    bhs.s .inside
    move.w d1,d3
.inside:
    cmpi.w #23,d3
    blo 5f
    lea inlet_width(pc),a0
    moveq #0,d1
    move.b (a0,d3.w),d1
    sub.w d1,d2
    bpl.s .slack
    /* Return the few rows that need a second width in the same tile. */
    lsl.w #5,d7
    move.w d6,d3
    lsr.w #7,d3
    or.w d3,d7
.slack:
    cmpi.w #8,d2
    blt.s .pin
    addq.w #4,d1
    cmpi.w #16,d2
    blt.s .pin
    addq.w #4,d1
    move.w (a6),d2
    sub.w 2(a6),d2
    addi.w #260,d2
    bra.s .cell_range
.pin:
    /* In a narrow lip the water follows the gate's exact centre. */
    move.w (a6),d2
    sub.w 2(a6),d2
    addi.w #260,d2
    sub.w d1,d2
    andi.w #-8,d2
    add.w d1,d2
    move.w #256,d3
    sub.w d2,d3
    lea -16(a6),a0
    tst.w d0
    beq.s .rim_four
    cmpi.w #223,d0
    bne.s .rim_eight
    lea -28(a6),a0
    bra.s .rim_four
.rim_eight:
    .set cp,0
    .rept 4
    move.w cp(a0),d4
    add.w d3,d4
    move.w d4,cp+2(a0)
    .set cp,cp+4
    .endr
.rim_four:
    .set cp,16
    .rept 4
    move.w cp(a0),d4
    add.w d3,d4
    move.w d4,cp+2(a0)
    .set cp,cp+4
    .endr
.cell_range:
    move.w d2,d3
    sub.w d1,d2
    add.w d1,d3
    lsr.w #2,d2
    lsr.w #2,d3
    andi.w #126,d2
    andi.w #126,d3
    add.w d6,d2
    add.w d6,d3
    move.w (a4),d4
    bne.s 2f
    move.w d3,2(a4)
    move.w d3,d4
2:  cmp.w d4,d2
    bhs 3f
    move.w d2,(a4)
    lea (a2,d2.w),a0
    lea (a3,d2.w),a1
    sub.w d4,d2
    jmp 3f(pc,d2.w)
    .rept 56
    move.w (a1)+,(a0)+
    .endr
3:  move.w 2(a4),d5
    cmp.w d5,d3
    bls 5f
    move.w d3,2(a4)
    lea (a2,d5.w),a0
    lea (a3,d5.w),a1
    sub.w d3,d5
    jmp 5f(pc,d5.w)
    .rept 56
    move.w (a1)+,(a0)+
    .endr
5:  addq.l #4,a4
    lea 32(a5),a5
    lea 32(a6),a6
    addq.w #8,d0
    cmpi.w #224,d0
    bne.s 6f
    subq.w #1,d0
    subq.l #4,a5
    subq.l #4,a6
6:  addi.w #128,d6
    cmpi.w #3840,d6
    bne 1b
    move.w d7,d0
    movem.l (sp)+,d2-d7/a2-a6
    rts
#endif
