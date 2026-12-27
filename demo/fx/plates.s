    .macro plate name
    .section .rodata.plate_\name,"a"
    .balign 4
    .globl art_\name
art_\name:
    .incbin "demo/assets/\name\().tiles"
    .endm
    plate horizon
    plate wordmark
    plate bay
    plate gate
    plate oracle
#if LINK_SIREN
    .section .rodata.plate_prism,"a"
    .balign 4
    .globl art_prism
art_prism:
    .incbin "braid.tiles"
#else
    plate prism
#endif
    plate shell
    .section .rodata.wings,"a"
    .balign 4
    .globl wing_patterns
wing_patterns:
    .incbin "demo/assets/wings.chr"
    .section .rodata.buoys,"a"
    .balign 4
    .globl buoys
buoys:
    .incbin "demo/assets/buoys.chr"
    .globl dive_pal
dive_pal:
    .incbin "demo/assets/dive.pal"
