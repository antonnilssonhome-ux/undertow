/* Call after sending the next row of VSRAM. The foreground can delay
   H interrupts by part of an instruction. First wait for the late part
   of this row, then spend two extra CPU clocks for every H count still
   to go. This absorbs most of the variation in the last poll and puts
   the shadow switch just beyond the right edge. Clobbers d0. */
    .macro waterline
    moveq #12,d0
8:  cmpi.b #96,0xc00009
    dbhs d0,8b
    move.b 0xc00009,d0
    subi.b #147,d0
    bcc.s 7f
    neg.b d0
    lsl.w d0,d0
7:  move.w #0x8c89,0xc00004
    .endm
