/* The inner loop of the terrain camera.

   d4 is the unoccluded top of this column relative to the horizon, measured
   in units of two bytes. A new high point gives a negative difference.
   That difference jumps into the tail of a run of one-word stores.
   Each store emits four horizontal pixels. The two scroll planes repeat
   those rows vertically. */
#include "trench_table.h"
    .include "trench_table.inc"

    .text
    .macro probe both=0, spacing=0, dest=a3
    move.w (a0)+,d0           /* direction field: the next 2D world delta */
    move.w (a1,d0.w),d0       /* encoded relief and surface */
    /* Each world cell selects an entire run of depths. The static depth
       number then fits in the signed byte of the indexed address. */
    move.l (4*sample)(a2,d0.w),d2
    .set sample,sample+1
    sub.w d4,d2
    .if \both
    bge.w 1f
    .else
    bge.s 1f
    .endif
    add.w d2,d4
    move.w d2,d3
    swap d2
    /* Each span jumps into a miniature texture. Its four brushes are
       the rock in d2, its lit edge in d0, a shadow in d7 and the glaze
       in d6. The generator keeps a free light step in every nibble. */
    .if \both
    move.w d2,d0
    add.w d7,d0
    /* A 68000 has an eight-bit PC displacement. A bias in d5 brings a
       full-height jump within that range. The PC base used by this
       indexed jump sits two bytes before the first store. */
    add.w d5,d3
    add.w d3,d3
    jmp 114(pc,d3.w)
    .set depth,72
    .rept 72
    /* Start the first course below the coping. Interleave the two
       columns to catch the light on the right of each recess. */
    .set level,(depth-1+\spacing/4)%\spacing
    .if ((depth==1)||(level==0))
    move.w d0,(a3)+
    move.w d0,(a4)+
    .elseif ((level==1)&&(depth>=7))
    move.w d7,(a3)+
    move.w d7,(a4)+
    .elseif ((level==2)&&(depth>=7))
    move.w d0,(a3)+
    move.w d6,(a4)+
    .elseif ((level>=3)&&(level<\spacing-1)&&(depth>=7))
    move.w d2,(a3)+
    move.w d0,(a4)+
    .else
    move.w d2,(a3)+
    move.w d2,(a4)+
    .endif
    .set depth,depth-1
    .endr
    .else
    /* The previous depth bounds the exposed wall height. The generator
       proves that 52 stores suffice once the two rays have separated. */
    jmp 106(pc,d3.w)
    .set depth,52
    .rept 51
    .set level,(depth-1)%\spacing
    .if ((level==0)&&(depth>=7)&&(sample<=LAST_COURSE))
    move.w d6,(\dest)+
    .elseif ((level==1)&&(depth>=7)&&(sample<=LAST_COURSE))
    move.w d5,(\dest)+
    .else
    move.w d2,(\dest)+
    .endif
    .set depth,depth-1
    .endr
    or.w d5,d2
    move.w d2,(\dest)+
    .endif
1:
    .endm

    .macro far dest
    .set sample,SHARED
    .irp distance,LATE_COURSES
    probe 0,\distance,\dest
    .endr
    move.w d1,d3
    sub.w d4,d3
    /* Fill ONLY the visible sky. The azimuth and the first visible
       scanline select the start of this slice of the far panorama. */
    adda.w d3,a6
    asr.w #2,d3
    bcc.s 3f
    move.w (a6)+,(\dest)+
    addq.w #1,d3
3:  add.w d3,d3
    jmp 74(pc,d3.w)
    .rept 36
    move.l (a6)+,(\dest)+
    .endr
    lea (FOG_ROWS*2)(a6),a6
    .endm

    .globl trench_march
trench_march:
    movea.l 4(sp),a0
    movem.l d2-d7/a2-a6,-(sp)
    move.w 28(a0),-(sp)
    move.w 30(a0),-(sp)
    movem.l (a0),a0-a6
    move.w #0x1111,d7
    move.w #0x5787,d6
    /* Load the bank offset once. d1 survives the complete pair of
       rays, so their two sky slices can share the same top coordinate. */
2:  move.w (a5)+,d1
    add.w 2(sp),d1
    move.w d1,d4
    subi.w #144,d1
    moveq #88,d5
    .set sample,0
    .irp distance,COURSES
    probe 1,\distance
    .endr
    move.w d4,-(sp)
    move.w #0x2222,d5
    far a3
    move.w (sp)+,d4
    lea (SHARED*2)(a0),a0
    far a4
    subq.w #1,(sp)
    bpl 2b
    addq.l #4,sp
    movem.l (sp)+,d2-d7/a2-a6
    rts

    .globl trench_pan
trench_pan:
    movea.l 4(sp),a0
    movea.l 8(sp),a1
    move.w 14(sp),d0         /* position of sunlight */
    move.w 18(sp),d1         /* angular phase of terrain */
    movem.l d2-d4/a2,-(sp)
    /* Two views of the surface. The foam on A has small holes where B
       flashes through. Shift B by one pixel to screen the terrain. */
    .rept 2
    .set band,0
    .rept 10
    move.w (14*band)(a1),d2
    asr.w #2,d2
    add.w d0,d2
    move.w d2,(a0)+
    .set band,band+1
    .endr
    move.w d1,d2
    swap d2
    move.w d1,d2
    .rept 9
    move.l d2,(a0)+
    .endr
    addq.w #2,d0
    addq.w #1,d1
    lea 214(a1),a1
    .endr
    lea -428(a1),a1
    move.w 38(sp),d0         /* first grain's Y */
    move.w d0,d1
    lsr.w #2,d1
    add.w 46(sp),d1          /* music accent */
    andi.w #3,d1
    add.w d1,d1
    lea .glints(pc),a2
    adda.w d1,a2
    neg.w d0
    move.w d0,d2
    sub.w 42(sp),d2          /* first grain's X */
    andi.w #255,d0
    .set grain,0
    .rept 16
    move.w d0,d4
    addi.w #128,d4
    move.w d4,(a0)+
    move.w #(grain+1),(a0)+
    move.w (a2)+,(a0)+
    move.w (14*grain)(a1),d3
    add.w d2,d3
    andi.w #511,d3
    bne.s 1f
    moveq #1,d3
1:  move.w d3,(a0)+
    addi.b #16,d0
    addi.w #73,d2
    .set grain,grain+1
    .endr
    movem.l (sp)+,d2-d4/a2
    rts

    /* A note picks a starting sparkle. The subsequent grains follow
       the next three sizes cyclically, wrapping every fourth entry. */
.glints:
    .rept 5
    .word 0xe000+SILT,0xe001+SILT,0xe002+SILT,0xe003+SILT
    .endr
