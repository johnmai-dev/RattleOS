/* User programs link at the base of the per-process user window
 * (0x1_0000_0000, 1 GiB). The kernel ELF loader maps LOAD segments
 * at their p_vaddr into the process page table. */
ENTRY(_start)
SECTIONS {
    . = 0x100000000;
    .text : { *(.text) *(.text.*) }
    .rattle.imports : { *(.rattle.imports) }
    .rodata : { *(.rodata) *(.rodata.*) }
    .data : { *(.data) *(.data.*) }
    .bss : {
        *(COMMON)
        *(.bss) *(.bss.*)
    }
    _user_end = .;
    /DISCARD/ : { *(.note*) *(.eh_frame*) *(.comment) }
}
