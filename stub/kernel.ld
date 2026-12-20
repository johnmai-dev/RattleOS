/* Link layout for the image the Rattle compiler joins its program into.
 * .multiboot must land in the first 8 KiB of the file for QEMU -kernel. */
ENTRY(_start)
SECTIONS {
    . = 0x100000;
    .text : {
        *(.multiboot)
        *(.text32)
        *(.text)
        *(.text.*)
    }
    .rattle.imports : { *(.rattle.imports) }
    .rodata : { *(.rodata) *(.rodata.*) }
    .data : { *(.data) *(.data.*) }
    .bss : {
        *(COMMON)
        *(.bss) *(.bss.*)
    }
    _kernel_end = .;
    /DISCARD/ : { *(.note*) *(.eh_frame*) *(.comment) }
}
