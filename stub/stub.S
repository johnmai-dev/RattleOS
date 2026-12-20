/* RattleOS machine boundary -- the ONLY non-Rattle code in the OS.
 *
 * Everything above this file (drivers, memory, scheduler, syscalls,
 * shell, ramfs, graphics) is Rattle. This stub exists because Rattle
 * has no freestanding target, no asm!/core::arch, and its asm fn can
 * only compute on its arguments: it cannot enter long mode, take an
 * interrupt, execute in/out, or switch stacks.
 *
 * Contents, exhaustively (each item is on the U3 intrinsic list in
 * USERSPACE.md; the final 100% Rattle goal replaces this file with
 * compiler-generated entry/trap code):
 *   1. Multiboot header + 32-bit entry: identity page tables, GDT
 *      (incl. TSS for ring3 trap stack switching), long mode,
 *      syscall MSRs, stack, call the Rattle main.
 *   2. Trap stubs (exceptions/IRQs/yield/syscall) that build a uniform
 *      frame, XSAVE the interrupted SIMD state, call Rattle's
 *      trap_dispatch, and resume whatever frame it returns (iretq).
 *   3. Trampolines for the foreign symbols the Rattle runtime imports
 *      (exit, mprotect, pthread_*). Before Rattle main runs they are
 *      minimal early-boot versions; afterwards each jumps through a
 *      slot Rattle registered to its internal implementation. They
 *      must bypass the export trampoline: its _enter entry itself
 *      calls pthread_getspecific, so an exported getspecific would
 *      recurse forever.
 *   4. Primitive instructions Rattle cannot express, exposed as
 *      functions: in/out, lidt, cli/sti/hlt, rdtsc, rdmsr/wrmsr,
 *      cr2/cr3, rdrand, cpuid, xsave/xrstor, int 0x81.
 */

.equ STACK_TOP, 0x2000000

/* ---------------- multiboot header ---------------- */
    .section .multiboot, "a"
    .balign 4
    .long 0x1BADB002          /* magic */
    .long 0x00000003          /* flags: page-align modules, memory info */
    .long -(0x1BADB002 + 0x3) /* checksum */

/* ---------------- 32-bit entry ---------------- */
    .section .text32, "ax"
    .code32
    .globl _start
_start:
    cli
    cld
    movl $boot_stack_top, %esp
    movl %eax, mb_magic
    movl %ebx, mb_info
    /* identity page tables: 0..4GiB, 2MiB pages, present+writable */
    movl $pml4, %edi
    movl $pdpt, %eax
    orl $3, %eax
    movl %eax, (%edi)
    movl $0, 4(%edi)
    movl $pdpt, %edi
    movl $pd0, %eax
    xorl %ecx, %ecx
1:  movl %eax, %edx
    orl $3, %edx
    movl %edx, (%edi,%ecx,8)
    movl $0, 4(%edi,%ecx,8)
    addl $0x1000, %eax
    incl %ecx
    cmpl $4, %ecx
    jne 1b
    movl $pd0, %edi
    xorl %ecx, %ecx
2:  movl %ecx, %eax
    shll $21, %eax
    orl $0x83, %eax
    movl %eax, (%edi,%ecx,8)
    movl $0, 4(%edi,%ecx,8)
    incl %ecx
    cmpl $2048, %ecx
    jne 2b
    lgdt gdt_ptr
    movl %cr4, %eax
    orl $0x406a0, %eax        /* PAE, PGE, OSFXSR, OSXMMEXCPT, OSXSAVE */
    movl %eax, %cr4
    movl $pml4, %eax
    movl %eax, %cr3
    movl $0xc0000080, %ecx    /* EFER */
    rdmsr
    orl $0x901, %eax          /* SCE, LME, NXE */
    wrmsr
    movl %cr0, %eax
    andl $~0xc, %eax          /* clear EM, TS */
    orl $0x80000003, %eax     /* PE, MP, PG */
    movl %eax, %cr0
    ljmp $0x08, $long_mode

/* ---------------- 64-bit entry ---------------- */
    .section .text, "ax"
    .code64
long_mode:
    movw $0x10, %ax
    movw %ax, %ds
    movw %ax, %es
    movw %ax, %fs
    movw %ax, %gs
    movw %ax, %ss
    /* TSS descriptor base = tss; load TR (ring3 traps switch to
     * tss.rsp0, updated per task by Rattle via asm_set_tss_rsp0) */
    leaq tss(%rip), %rax
    leaq gdt(%rip), %rcx
    movw %ax, 0x2a(%rcx)
    shrq $16, %rax
    movb %al, 0x2c(%rcx)
    movb %ah, 0x2f(%rcx)
    shrq $16, %rax
    movl %eax, 0x30(%rcx)
    movw $104, tss+102(%rip)  /* iomap base = TSS limit */
    movw $0x28, %ax
    ltr %ax
    movq $STACK_TOP, %rsp
    xorq %rbp, %rbp
    /* enable x87/SSE/AVX state */
    xorl %ecx, %ecx
    xgetbv
    orl $7, %eax
    xsetbv
    fninit
    /* syscall MSRs: STAR (kernel CS 0x08, SS 0x10), LSTAR, SFMASK IF|DF */
    movl $0xc0000081, %ecx
    movl $0, %eax
    movl $0x00100008, %edx
    wrmsr
    movl $0xc0000082, %ecx
    movq $syscall_entry, %rax
    movq %rax, %rdx
    shrq $32, %rdx
    wrmsr
    movl $0xc0000084, %ecx
    movl $0x600, %eax
    xorl %edx, %edx
    wrmsr
    /* Linux-like stack for the Rattle runtime _start, which derives
     * the stack top from the argv/envp string addresses: the strings
     * themselves must live near the top of the stack. */
    movq $STACK_TOP, %rsp
    subq $0x100, %rsp
    movq %rsp, %r12           /* string area */
    movabs $0x00736f74746172, %rax   /* "rattleos\0" */
    movq %rax, (%r12)
    movabs $0x6d7265743d4d5245, %rax /* "TERM=ter" */
    movq %rax, 16(%r12)
    movabs $0x000000006d, %rax       /* "m\0" */
    movq %rax, 24(%r12)
    movabs $0x243f6a8885a308d3, %rax /* AT_RANDOM bytes */
    movq %rax, 32(%r12)
    movabs $0x13198a2e03707344, %rax
    movq %rax, 40(%r12)
    leaq -0x100(%r12), %rsp   /* argc layout below the strings */
    pushq $0                  /* AT_NULL */
    pushq $0
    leaq 32(%r12), %rax
    pushq %rax                /* AT_RANDOM */
    pushq $25
    pushq %r12                /* AT_EXECFN */
    pushq $31
    pushq $100                /* AT_CLKTCK */
    pushq $17
    pushq $4096               /* AT_PAGESZ */
    pushq $6
    pushq $_start             /* AT_ENTRY */
    pushq $9
    pushq $0                  /* envp NULL */
    leaq 16(%r12), %rax
    pushq %rax                /* envp[0] */
    pushq $0                  /* argv NULL */
    pushq %r12                /* argv[0] */
    pushq $1                  /* argc */
    movq (%rsp), %rdi
    leaq 8(%rsp), %rsi
    leaq 24(%rsp), %rdx       /* envp */
    andq $-16, %rsp
    call main
    movl %eax, %edi
    call exit
3:  cli
    hlt
    jmp 3b


/* ---------------- trap entry ----------------
 * Uniform frame (must match Frame in kernel/src/sched.rt):
 *   r15 r14 r13 r12 rbp rbx r11 r10 r9 r8 rax rcx rdx rsi rdi
 *   vector error rip cs rflags rsp ss
 * trap_dispatch(frame, xsave_area) -> { frame, xsave_area } in rax:rdx.
 * The stub XSAVEs the interrupted SIMD state into a stack area before
 * the call (Rattle handler code may use AVX) and XRSTORs whatever the
 * scheduler left in the area afterwards. */
.macro PUSH_REGS
    pushq %rdi
    pushq %rsi
    pushq %rdx
    pushq %rcx
    pushq %rax
    pushq %r8
    pushq %r9
    pushq %r10
    pushq %r11
    pushq %rbx
    pushq %rbp
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
.endm

.macro POP_REGS
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rbp
    popq %rbx
    popq %r11
    popq %r10
    popq %r9
    popq %r8
    popq %rax
    popq %rcx
    popq %rdx
    popq %rsi
    popq %rdi
.endm

trap_common:
    cmpb $0, rattle_ready(%rip)
    je early_trap
    movq %rsp, %rbx           /* frame */
    subq $1152, %rsp
    movq %rsp, %rsi
    addq $63, %rsi
    andq $-64, %rsi           /* xsave area, 64-byte aligned */
    /* zero the area first: XSAVE does not clear the header reserved
     * bytes, and XRSTOR faults if they are nonzero */
    movq %rsi, %rdi
    movl $1024, %ecx
    xorl %eax, %eax
    cld
    rep stosb
    movl $7, %eax
    xorl %edx, %edx
    xsave (%rsi)
    movq %rbx, %rdi
    andq $-16, %rsp
    incq in_trap(%rip)
    call trap_dispatch
    decq in_trap(%rip)
    movq %rax, %rsp           /* frame to resume */
    movq %rdx, %rcx
    movl $7, %eax
    xorl %edx, %edx
    xrstor (%rcx)             /* SIMD state the scheduler selected */
    POP_REGS
    cmpq $257, (%rsp)         /* fabricated task-start frame? */
    je 4f
    addq $16, %rsp            /* skip vector, error */
    iretq
4:  movq 16(%rsp), %rcx       /* rip */
    movq 40(%rsp), %rsp       /* new stack */
    jmp *%rcx

.macro STUB vec, has_error
    .globl trap_stub_\vec
trap_stub_\vec:
    .if \has_error == 0
    pushq $0
    .endif
    pushq $\vec
    PUSH_REGS
    jmp trap_common
.endm

STUB 0, 0
STUB 1, 0
STUB 2, 0
STUB 3, 0
STUB 4, 0
STUB 5, 0
STUB 6, 0
STUB 7, 0
STUB 8, 1
STUB 9, 0
STUB 10, 1
STUB 11, 1
STUB 12, 1
STUB 13, 1
STUB 14, 1
STUB 15, 0
STUB 16, 0
STUB 17, 1
STUB 18, 0
STUB 19, 0
STUB 20, 0
STUB 21, 1
STUB 22, 0
STUB 23, 0
STUB 24, 0
STUB 25, 0
STUB 26, 0
STUB 27, 0
STUB 28, 0
STUB 29, 1
STUB 30, 1
STUB 31, 0
STUB 32, 0
STUB 33, 0
STUB 34, 0
STUB 35, 0
STUB 36, 0
STUB 37, 0
STUB 38, 0
STUB 39, 0
STUB 40, 0
STUB 41, 0
STUB 42, 0
STUB 43, 0
STUB 44, 0
STUB 45, 0
STUB 46, 0
STUB 47, 0
STUB 129, 0

/* syscall instruction entry: rcx=rip, r11=rflags, rax=number,
 * rdi/rsi/rdx/r10/r8/r9=args. Ring0 callers (kernel heap/locks
 * compatibility slots) keep their stack; ring3 callers are
 * recognised by rsp in the user window (>= 0x1_0000_0000) and
 * switched to the current task's kernel stack (single CPU,
 * interrupts masked by SFMASK, so a global scratch is safe).
 * Returns via iretq for both rings. */
    .globl syscall_entry
    .balign 16
syscall_entry:
    cmpq user_window_base(%rip), %rsp
    jae user_syscall_entry
    pushq $0x10               /* ss */
    pushq $0                  /* rsp placeholder */
    pushq %r11                /* rflags */
    pushq $0x08               /* cs */
    pushq %rcx                /* rip */
    pushq $0                  /* error */
    pushq $256                /* vector */
    PUSH_REGS
    leaq 176(%rsp), %rax
    movq %rax, 160(%rsp)      /* original rsp */
    jmp trap_common
user_syscall_entry:
    movq %rsp, user_rsp_scratch(%rip)
    movq syscall_kernel_stack(%rip), %rsp
    pushq $0x23               /* user ss */
    pushq user_rsp_scratch(%rip)
    pushq %r11                /* rflags */
    pushq $0x1b               /* user cs */
    pushq %rcx                /* rip */
    pushq $0                  /* error */
    pushq $256                /* vector */
    PUSH_REGS
    jmp trap_common

/* ---------------- runtime foreign trampolines ----------------
 * The Rattle runtime imports these names; Rattle code may not export
 * them (the compiler reserves them), so each is one jump into the
 * Rattle implementation. */
    .globl exit, mprotect, pthread_create, pthread_detach, pthread_self
    .globl pthread_key_create, pthread_getspecific, pthread_setspecific
exit:
    cmpb $0, rattle_ready(%rip)
    jne slot_exit
    movw $0x31, %ax
    movw $0x501, %dx
    outw %ax, %dx
6:  cli
    hlt
    jmp 6b
mprotect:
    /* Identity map is RWX in v1. This must not call Rattle code:
     * _enter calls mprotect while allocating a borrowed stack, and
     * a Rattle adapter entry would recurse into _enter. */
    xorl %eax, %eax
    ret
pthread_create:
    cmpb $0, rattle_ready(%rip)
    jne slot_pthread_create
    movl $11, %eax            /* EAGAIN: no threads before main */
    ret
pthread_detach:
    cmpb $0, rattle_ready(%rip)
    jne slot_pthread_detach
    xorl %eax, %eax
    ret
pthread_self:
    cmpb $0, rattle_ready(%rip)
    jne slot_pthread_self
    movl $1, %eax
    ret
pthread_key_create:
    cmpb $0, rattle_ready(%rip)
    jne slot_pthread_key_create
    movq early_key_count(%rip), %rax
    cmpq $32, %rax
    jae 7f
    movl %eax, (%rdi)
    incq early_key_count(%rip)
    xorl %eax, %eax
    ret
7:  movl $11, %eax
    ret
pthread_getspecific:
    cmpq $32, %rdi
    jae 8f
    cmpb $0, rattle_ready(%rip)
    je 10f
    /* In trap context, key 0 returns the dedicated kernel thread
     * state registered by Rattle. Without this, a trap taken while
     * a fresh thread is still being adopted (key 0 == 0) would make
     * the handler's _enter adopt recursively on every syscall. */
    testq %rdi, %rdi
    jnz 12f
    cmpq $0, in_trap(%rip)
    je 12f
    movq kernel_state_value(%rip), %rax
    testq %rax, %rax
    jz 12f
    ret
12:
    /* tasks[current].pthread_keys[key], layout registered by Rattle.
     * This must not call Rattle code: _enter calls getspecific, and
     * every Rattle export entry goes through _enter. */
    movq key_current_ptr(%rip), %rax
    movq (%rax), %rax
    imulq key_stride(%rip), %rax
    addq key_tasks_base(%rip), %rax
    addq key_keys_offset(%rip), %rax
    movq (%rax,%rdi,8), %rax
    ret
10: leaq early_keys(%rip), %rax
    movq (%rax,%rdi,8), %rax
    ret
8:  xorl %eax, %eax
    ret
pthread_setspecific:
    cmpq $32, %rdi
    jae 9f
    cmpb $0, rattle_ready(%rip)
    je 11f
    movq key_current_ptr(%rip), %rax
    movq (%rax), %rax
    imulq key_stride(%rip), %rax
    addq key_tasks_base(%rip), %rax
    addq key_keys_offset(%rip), %rax
    movq %rsi, (%rax,%rdi,8)
    xorl %eax, %eax
    ret
11: leaq early_keys(%rip), %rax
    movq %rsi, (%rax,%rdi,8)
9:  xorl %eax, %eax
    ret


slot_exit: movq foreign_slots+0(%rip), %rax; jmp *%rax
slot_mprotect: movq foreign_slots+8(%rip), %rax; jmp *%rax
slot_pthread_create: movq foreign_slots+16(%rip), %rax; jmp *%rax
slot_pthread_detach: movq foreign_slots+24(%rip), %rax; jmp *%rax
slot_pthread_self: movq foreign_slots+32(%rip), %rax; jmp *%rax
slot_pthread_key_create: movq foreign_slots+40(%rip), %rax; jmp *%rax

    .globl asm_register_foreign, asm_read_r13, asm_read_r14
asm_register_foreign:
    movq %rdi, foreign_slots+0(%rip)
    movq %rsi, foreign_slots+8(%rip)
    movq %rdx, foreign_slots+16(%rip)
    movq %rcx, foreign_slots+24(%rip)
    movq %r8, foreign_slots+32(%rip)
    movq %r9, foreign_slots+40(%rip)
    ret
    .globl asm_get_in_trap, asm_set_in_trap
asm_get_in_trap:
    movq in_trap(%rip), %rax
    ret
asm_set_in_trap:
    movq %rdi, in_trap(%rip)
    ret
    .globl asm_register_kernel_state
asm_register_kernel_state:
    movq %rdi, kernel_state_value(%rip)
    ret
    .globl asm_register_key_storage
asm_register_key_storage:
    movq %rdi, key_tasks_base(%rip)
    movq %rsi, key_stride(%rip)
    movq %rdx, key_keys_offset(%rip)
    movq %rcx, key_current_ptr(%rip)
    ret
asm_read_r13: movq %r13, %rax; ret
    .globl asm_foreign_slot
asm_foreign_slot:
    leaq foreign_slots(%rip), %rax
    movq (%rax,%rdi,8), %rax
    ret
asm_read_r14: movq %r14, %rax; ret

/* ---------------- primitives for Rattle ---------------- */
    .globl asm_inb, asm_outb, asm_inw, asm_outw, asm_inl, asm_outl
asm_inb:  movl %edi, %edx; inb %dx, %al; movzbq %al, %rax; ret
asm_outb: movl %edi, %edx; movl %esi, %eax; outb %al, %dx; ret
asm_inw:  movl %edi, %edx; inw %dx, %ax; movzwq %ax, %rax; ret
asm_outw: movl %edi, %edx; movl %esi, %eax; outw %ax, %dx; ret
asm_inl:  movl %edi, %edx; inl %dx, %eax; ret
asm_outl: movl %edi, %edx; movl %esi, %eax; outl %eax, %dx; ret

    .globl asm_mb_info, asm_mb_magic, asm_kernel_end, asm_trap_stub
asm_mb_info:    movl mb_info, %eax; ret
asm_mb_magic:   movl mb_magic, %eax; ret
asm_kernel_end: movq $_kernel_end, %rax; ret
asm_trap_stub:  leaq trap_stub_table(%rip), %rax
                movq (%rax,%rdi,8), %rax; ret

    .globl asm_lidt, asm_cli, asm_sti, asm_hlt, asm_pause, asm_int81
    .globl asm_irq_save, asm_irq_restore
asm_lidt:       lidt (%rdi); ret
asm_cli:        cli; ret
asm_sti:        sti; ret
asm_hlt:        hlt; ret
asm_pause:      pause; ret
asm_int81:      int $0x81; ret
asm_irq_save:   pushfq; popq %rax; cli; ret
asm_irq_restore: pushq %rdi; popfq; ret

    .globl asm_rdtsc, asm_rdmsr, asm_wrmsr, asm_read_cr2
    .globl asm_read_cr3, asm_write_cr3, asm_rdrand, asm_cpuid
    .globl asm_xsave, asm_xrstor, asm_invlpg
    .globl asm_boot_pml4, asm_boot_pdpt
    .globl asm_set_tss_rsp0, asm_set_syscall_stack
asm_boot_pml4: leaq pml4(%rip), %rax; ret
asm_boot_pdpt: leaq pdpt(%rip), %rax; ret
asm_set_tss_rsp0: movq %rdi, tss+4(%rip); ret
asm_set_syscall_stack: movq %rdi, syscall_kernel_stack(%rip); ret
    .globl asm_set_ready, asm_early_mmap_top
    .globl asm_early_key_count, asm_early_key_value
asm_set_ready: movb $1, rattle_ready(%rip); ret
asm_early_mmap_top: movq early_mmap_top(%rip), %rax; ret
asm_early_key_count: movq early_key_count(%rip), %rax; ret
asm_early_key_value:
    cmpq $32, %rdi
    jae 8b
    leaq early_keys(%rip), %rax
    movq (%rax,%rdi,8), %rax
    ret
asm_rdtsc:  rdtsc; shlq $32, %rdx; orq %rdx, %rax; ret
asm_rdmsr:  movl %edi, %ecx; rdmsr; shlq $32, %rdx; orq %rdx, %rax; ret
asm_wrmsr:  movl %edi, %ecx; movq %rsi, %rax; movq %rsi, %rdx
            shrq $32, %rdx; wrmsr; ret
asm_read_cr2: movq %cr2, %rax; ret
asm_read_cr3: movq %cr3, %rax; ret
asm_write_cr3: movq %rdi, %cr3; ret
asm_rdrand: rdrand %rax; jnc 5f; ret
5:          xorl %eax, %eax; ret
asm_cpuid:  pushq %rbx; movl %edi, %eax; movl %esi, %ecx; cpuid
            movl %eax, (%rdx); movl %ebx, 4(%rdx)
            movl %ecx, 8(%rdx); movl %edx, 12(%rdx)
            popq %rbx; ret
asm_xsave:
    /* capture into an aligned static area, copy to (possibly
     * unaligned) destination in rdi */
    pushq %rdi
    leaq xsave_capture(%rip), %rdi
    movl $1024, %ecx
    xorl %eax, %eax
    cld
    rep stosb
    leaq xsave_capture(%rip), %rsi
    movl $7, %eax
    xorl %edx, %edx
    xsave (%rsi)
    popq %rdi
    movl $1024, %ecx
    rep movsb
    ret
asm_xrstor: movl $7, %eax; xorl %edx, %edx; xrstor (%rdi); ret
asm_invlpg: invlpg (%rdi); ret


/* ---- early-boot trap handling ----
 * Before Rattle main runs, the runtime startup itself issues syscalls
 * (mmap for argv/env copies, sysinfo, getrlimit, sigprocmask) and
 * pthread_key calls. It cannot call Rattle exports yet: their entry
 * trampoline (_enter) needs the thread key startup has not created.
 * So until Rattle main sets rattle_ready, syscalls are answered here
 * with the smallest possible implementations. Frame offsets:
 * rax 80, rdx 96, rsi 104, rdi 112, r10 56, r8 72, r9 64. */
early_trap:
    movq 80(%rsp), %rax       /* syscall number */
    movq 112(%rsp), %rdi
    movq 104(%rsp), %rsi
    movq 96(%rsp), %rdx
    movq 56(%rsp), %r10
    movq 72(%rsp), %r8
    cmpq $9, %rax
    je early_mmap
    cmpq $11, %rax
    je early_zero
    cmpq $10, %rax
    je early_zero
    cmpq $99, %rax
    je early_sysinfo
    cmpq $97, %rax
    je early_getrlimit
    cmpq $14, %rax
    je early_sigprocmask
    cmpq $13, %rax
    je early_zero
    cmpq $1, %rax
    je early_write
    cmpq $0, %rax
    je early_eagain
    cmpq $318, %rax
    je early_getrandom
    cmpq $228, %rax
    je early_clock
    cmpq $202, %rax
    je early_futex
    cmpq $231, %rax
    je early_exit
    cmpq $60, %rax
    je early_exit
    cmpq $39, %rax
    je early_one
    cmpq $186, %rax
    je early_one
    cmpq $218, %rax
    je early_one
    cmpq $24, %rax
    je early_zero
    cmpq $158, %rax
    je early_arch_prctl
    movq $-38, %rax           /* -ENOSYS */
    jmp early_done
early_zero:
    xorl %eax, %eax
    jmp early_done
early_one:
    movl $1, %eax
    jmp early_done
early_eagain:
    movq $-11, %rax
    jmp early_done
early_exit:
    movw $0x31, %ax
    movw $0x501, %dx
    outw %ax, %dx
6:  cli
    hlt
    jmp 6b
early_mmap:
    cmpq $-1, %r8             /* fd must be -1 */
    jne early_enomem
    testq $0x10, %r10         /* MAP_FIXED: take addr as given */
    jnz early_mmap_fixed
    movq early_mmap_top(%rip), %rax
    testq %rax, %rax
    jnz 1f
    /* top = 1MiB + mem_upper KiB from multiboot info */
    movl mb_info(%rip), %eax
    movl 8(%rax), %eax
    shlq $10, %rax
    addq $0x100000, %rax
    andq $-4096, %rax
1:  movq %rsi, %rcx
    addq $4095, %rcx
    andq $-4096, %rcx
    subq %rcx, %rax
    movq %rax, early_mmap_top(%rip)
    /* zero [rax, rax+rcx) */
    movq %rax, %rdi
    pushq %rax
    xorl %eax, %eax
    rep stosb
    popq %rax
    jmp early_done
early_mmap_fixed:
    movq %rdi, %rax
    pushq %rax
    movq %rsi, %rcx
    xorl %eax, %eax
    rep stosb
    popq %rax
    jmp early_done
early_enomem:
    movq $-12, %rax
    jmp early_done
early_sysinfo:
    movq %rdi, %rcx
    xorl %eax, %eax
    movl $112, %edx
2:  movb $0, (%rcx)
    incq %rcx
    decl %edx
    jnz 2b
    movl mb_info(%rip), %eax
    movl 8(%rax), %eax
    shlq $10, %rax
    addq $0x100000, %rax
    movq %rax, 32(%rdi)       /* totalram */
    movq %rax, 40(%rdi)       /* freeram */
    movl $1, 104(%rdi)        /* mem_unit */
    xorl %eax, %eax
    jmp early_done
early_getrlimit:
    cmpq $3, %rdi             /* RLIMIT_STACK */
    je 3f
    movq $-1, (%rsi)
    movq $-1, 8(%rsi)
    jmp 4f
3:  movq $0x800000, (%rsi)
    movq $-1, 8(%rsi)
4:  xorl %eax, %eax
    jmp early_done
early_sigprocmask:
    cmpq $2, %rdi
    ja early_einval
    cmpq $8, %r10
    jne early_einval
    xorl %eax, %eax
    jmp early_done
early_einval:
    movq $-22, %rax
    jmp early_done
early_write:
    /* rsi=buf, rdx=count; serial out, init UART once */
    cmpb $0, early_serial_ready(%rip)
    jne 5f
    movb $1, early_serial_ready(%rip)
    movw $0x3f9, %dx
    xorb %al, %al
    outb %al, %dx
    movw $0x3fb, %dx
    movb $0x80, %al
    outb %al, %dx
    movw $0x3f8, %dx
    movb $0x01, %al
    outb %al, %dx
    movw $0x3f9, %dx
    xorb %al, %al
    outb %al, %dx
    movw $0x3fb, %dx
    movb $0x03, %al
    outb %al, %dx
    movw $0x3fa, %dx
    movb $0xc7, %al
    outb %al, %dx
    movw $0x3fc, %dx
    movb $0x0b, %al
    outb %al, %dx
5:  movq 104(%rsp), %rsi
    movq 96(%rsp), %rdx
    xorl %ecx, %ecx
6:  cmpq %rdx, %rcx
    jae 7f
    movw $0x3fd, %dx
8:  inb %dx, %al
    testb $0x20, %al
    jz 8b
    movb (%rsi,%rcx), %al
    movw $0x3f8, %dx
    outb %al, %dx
    incq %rcx
    movq 96(%rsp), %rdx
    jmp 6b
7:  movq %rcx, %rax
    jmp early_done
early_getrandom:
    xorl %ecx, %ecx
    rdtsc
    shlq $32, %rdx
    orq %rdx, %rax
    movq %rax, %r8
9:  cmpq %rsi, %rcx
    jae 10f
    movq %r8, %rax
    shlq $13, %rax
    xorq %rax, %r8
    movq %r8, %rax
    shrq $7, %rax
    xorq %rax, %r8
    movq %r8, %rax
    shlq $17, %rax
    xorq %rax, %r8
    movb %r8b, (%rdi,%rcx)
    incq %rcx
    jmp 9b
10: movq %rsi, %rax
    jmp early_done
early_clock:
    movq $0, (%rsi)
    movq $0, 8(%rsi)
    xorl %eax, %eax
    jmp early_done
early_futex:
    andq $0x7f, %rsi
    cmpq $1, %rsi
    je early_zero
    jmp early_eagain
early_arch_prctl:
    cmpq $0x1002, %rdi        /* ARCH_SET_FS */
    je 11f
    cmpq $0x1003, %rdi        /* ARCH_GET_FS */
    je 12f
    jmp early_einval
11: movl $0xc0000100, %ecx
    movq %rsi, %rax
    movq %rsi, %rdx
    shrq $32, %rdx
    wrmsr
    xorl %eax, %eax
    jmp early_done
12: movl $0xc0000100, %ecx
    rdmsr
    shlq $32, %rdx
    orq %rdx, %rax
    movq %rax, (%rsi)
    xorl %eax, %eax
    jmp early_done
early_done:
    movq %rax, 80(%rsp)       /* return value into frame */
    POP_REGS
    addq $16, %rsp
    iretq

/* ---------------- data ---------------- */
    .section .data
    .balign 8
gdt:
    .quad 0                   /* null */
    .quad 0x00af9a000000ffff  /* 0x08 kernel code64 */
    .quad 0x00cf92000000ffff  /* 0x10 kernel data */
    .quad 0x00affa000000ffff  /* 0x18 user code64 */
    .quad 0x00cff2000000ffff  /* 0x20 user data */
    .quad 0x0000890000000067  /* 0x28 TSS (base patched at boot) */
    .quad 0
gdt_end:
gdt_ptr:
    .word gdt_end - gdt - 1
    .long gdt

    .section .data
    .balign 8
mb_magic: .long 0
mb_info:  .long 0
rattle_ready: .byte 0
    .balign 8
early_mmap_top: .quad 0
early_key_count: .quad 0
early_serial_ready: .byte 0
    .balign 8
early_keys: .skip 256
foreign_slots: .skip 64
in_trap: .quad 0
kernel_state_value: .quad 0
key_tasks_base: .quad 0
key_stride: .quad 0
key_keys_offset: .quad 0
key_current_ptr: .quad 0
    .balign 64
xsave_capture: .skip 1024
trap_stub_table:
    .quad trap_stub_0, trap_stub_1, trap_stub_2, trap_stub_3
    .quad trap_stub_4, trap_stub_5, trap_stub_6, trap_stub_7
    .quad trap_stub_8, trap_stub_9, trap_stub_10, trap_stub_11
    .quad trap_stub_12, trap_stub_13, trap_stub_14, trap_stub_15
    .quad trap_stub_16, trap_stub_17, trap_stub_18, trap_stub_19
    .quad trap_stub_20, trap_stub_21, trap_stub_22, trap_stub_23
    .quad trap_stub_24, trap_stub_25, trap_stub_26, trap_stub_27
    .quad trap_stub_28, trap_stub_29, trap_stub_30, trap_stub_31
    .quad trap_stub_32, trap_stub_33, trap_stub_34, trap_stub_35
    .quad trap_stub_36, trap_stub_37, trap_stub_38, trap_stub_39
    .quad trap_stub_40, trap_stub_41, trap_stub_42, trap_stub_43
    .quad trap_stub_44, trap_stub_45, trap_stub_46, trap_stub_47
    .rept 81
    .quad trap_stub_32
    .endr
    .quad trap_stub_129
    .rept 126
    .quad trap_stub_32
    .endr

    .balign 8
syscall_kernel_stack: .quad 0x2000000
user_window_base: .quad 0x100000000
user_rsp_scratch: .quad 0
    .balign 16
tss: .skip 104

    .section .bss
    .balign 4096
pml4: .skip 4096
pdpt: .skip 4096
pd0:  .skip 16384
    .balign 16
boot_stack: .skip 16384
boot_stack_top:

    .section .note.GNU-stack, "", @progbits
