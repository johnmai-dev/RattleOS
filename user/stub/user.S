/* RattleOS user-program machine boundary.
 *
 * Every user program links this stub. It contains only what Rattle
 * cannot express: the entry point that hands the kernel-built
 * argc/argv/envp stack layout to the Rattle runtime, the syscall
 * instruction primitive, and the foreign symbols the Rattle runtime
 * imports (exit, mprotect, pthread_*), translated to RattleOS native
 * syscalls. pthread_getspecific/setspecific go through a native
 * syscall from asm: a Rattle implementation would recurse through
 * the export entry (_enter calls getspecific). All program logic,
 * including the rattleos-rt runtime library, is Rattle.
 *
 * Native syscall numbers are defined in user/rt/src/lib.rt and
 * kernel/src/abi.rt (4096+). Arguments rdi/rsi/rdx/r10/r8/r9,
 * number rax, result rax; rcx/r11 clobbered by the instruction.
 */
    .section .text, "ax"
    .code64
    .globl _start
_start:
    /* Kernel built a Linux-shaped initial stack (argc, argv..., 0,
     * envp..., 0, auxv...) because the Rattle runtime _start derives
     * the stack top from the argv/envp string addresses. Save
     * argc/argv/envp for rattleos-rt, then call the runtime main. */
    movq (%rsp), %rdi
    leaq 8(%rsp), %rsi
    movq %rdi, rt_argc(%rip)
    movq %rsi, rt_argv(%rip)
    leaq 16(%rsp,%rdi,8), %rdx
    movq %rdx, rt_envp(%rip)
    andq $-16, %rsp
    call main
    xorl %edi, %edi           /* main() -> (); exit code 0 unless
                               * the program called rt::exit itself */
    movl $4096, %eax          /* SYS_EXIT */
    syscall
1:  jmp 1b

    .globl asm_syscall
asm_syscall:
    /* asm_syscall(num, a1, a2, a3, a4, a5): shift into syscall regs */
    movq %rdi, %rax
    movq %rsi, %rdi
    movq %rdx, %rsi
    movq %rcx, %rdx
    movq %r8, %r10
    movq %r9, %r8
    xorl %r9d, %r9d
    syscall
    ret

    .globl asm_rt_argc, asm_rt_argv
asm_rt_argc: movq rt_argc(%rip), %rax; ret
asm_rt_argv: movq rt_argv(%rip), %rax; ret
    .globl asm_thread_exit_addr, asm_rt_arg_copy
asm_thread_exit_addr:
    leaq rattleos_thread_exit(%rip), %rax; ret
/* asm_rt_arg_copy(i, buf, cap) -> len copied (no NUL) */
asm_rt_arg_copy:
    cmpq rt_argc(%rip), %rdi
    jae 3f
    movq rt_argv(%rip), %rax
    movq (%rax,%rdi,8), %rax
    xorl %ecx, %ecx
1:  cmpq %rdx, %rcx
    jae 2f
    movzbq (%rax,%rcx), %r8
    testb %r8b, %r8b
    jz 2f
    movb %r8b, (%rsi,%rcx)
    incq %rcx
    jmp 1b
2:  movq %rcx, %rax
    ret
3:  xorl %eax, %eax
    ret

/* ---- foreign symbols the Rattle runtime imports ---- */
    .globl exit, mprotect, pthread_create, pthread_detach, pthread_self
    .globl pthread_key_create, pthread_getspecific, pthread_setspecific
exit:
    movl $4096, %eax          /* SYS_EXIT(code in rdi) */
    syscall
1:  jmp 1b
mprotect:
    /* User pages are RWX in v1; must not call Rattle code (_enter
     * calls mprotect while allocating a borrowed stack). */
    xorl %eax, %eax
    ret
pthread_create:
    /* (tid_out, attr, start, arg) -> SYS_THREAD_CREATE(start, arg,
     * exit_trampoline); tid_out written here. */
    pushq %rbx
    movq %rdi, %rbx
    movq %rdx, %rdi
    movq %rcx, %rsi
    leaq rattleos_thread_exit(%rip), %rdx
    movl $4109, %eax          /* SYS_THREAD_CREATE */
    syscall
    testq %rax, %rax
    js 2f
    movq %rax, (%rbx)
    xorl %eax, %eax
    popq %rbx
    ret
2:  movl $11, %eax            /* EAGAIN */
    popq %rbx
    ret
pthread_detach:
    movl $4124, %eax          /* SYS_THREAD_DETACH(tid) */
    syscall
    xorl %eax, %eax
    ret
pthread_self:
    movl $4123, %eax          /* SYS_THREAD_SELF */
    syscall
    ret
pthread_key_create:
    pushq %rbx
    movq %rdi, %rbx
    movl $4122, %eax          /* SYS_KEY_CREATE */
    syscall
    testq %rax, %rax
    js 2f
    movl %eax, (%rbx)
    xorl %eax, %eax
    popq %rbx
    ret
2:  movl $11, %eax
    popq %rbx
    ret
pthread_getspecific:
    movl $4120, %eax          /* SYS_GETSPECIFIC(key) */
    syscall
    ret
pthread_setspecific:
    movl $4121, %eax          /* SYS_SETSPECIFIC(key, value) */
    syscall
    xorl %eax, %eax
    ret

    .globl asm_poke32
asm_poke32:
    movl %esi, (%rdi)
    ret
    .globl rattleos_thread_exit
rattleos_thread_exit:
    /* thread_create returns here. Linux pthread would run the key
     * destructor (_end_thread) and release this thread's TLS, heap and
     * borrowed stack. A raw SYS_THREAD_EXIT skips that, so every worker
     * leaks its mappings and a multi-thread render exhausts user VA. */
    subq $8, %rsp
    /* Filled in after rattle link: the runtime symbols sit too far
     * from this stub for a PC-relative reference. */
    movq rattleos_thread_key_slot(%rip), %rax
    testq %rax, %rax
    jz 1f
    movq (%rax), %rdi
    testq %rdi, %rdi
    jz 1f
    subq $1, %rdi
    call pthread_getspecific
    testq %rax, %rax
    jz 1f
    movq %rax, %rdi
    movq rattleos_end_thread_slot(%rip), %r11
    testq %r11, %r11
    jz 1f
    call *%r11
1:  addq $8, %rsp
    xorl %edi, %edi
    movl $4097, %eax          /* SYS_THREAD_EXIT */
    syscall
2:  jmp 2b

    .section .data
    .balign 8
rt_argc: .quad 0
rt_argv: .quad 0
rt_envp: .quad 0
    .globl rattleos_thread_key_slot, rattleos_end_thread_slot
rattleos_thread_key_slot: .quad 0
rattleos_end_thread_slot: .quad 0

    .section .note.GNU-stack, "", @progbits
