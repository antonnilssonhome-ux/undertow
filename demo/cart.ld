OUTPUT_ARCH(m68k)
ENTRY(reset)
MEMORY
{
    cart (rx) : ORIGIN = 0, LENGTH = 4M
    workram (rwx) : ORIGIN = 0xffff0000, LENGTH = 64K
}
SECTIONS
{
    .text 0 :
    {
        KEEP(*(.vectors))
        *(.text .text.*)
        . = ALIGN(4);
        *(.rodata .rodata.* .rodata_bin)
        . = ALIGN(4);
    } > cart
    .data :
    {
        _init_start = .;
        *(.data .data.*)
        . = ALIGN(4);
        _init_end = .;
    } > workram AT>cart
    _init_src = LOADADDR(.data);
    .bss (NOLOAD) :
    {
        *(.arena)
        *(.bss .bss.* COMMON)
        . = ALIGN(4);
        _bss_end = .;
    } > workram
    ASSERT(_bss_end <= 0xfffff000, "Less than 4 KiB left for the stack")
    /DISCARD/ : { *(.comment .eh_frame .note*) }
}
