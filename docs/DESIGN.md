# RattleOS DESIGN

RattleOS is a from-scratch x86-64 OS written in
[Rattle](https://github.com/anthropics/rattle) (commit `3237c14`,
2026-12-17 research preview), booted by QEMU via multiboot1 with an
initramfs module (`-initrd`).

## Why this layering

Rattle has no freestanding target today: it supports x86-64 Linux
userspace only, and kernel development is an upstream open
question. There is no `asm!`/`core::arch`/`static mut`/
`read_volatile`, and a proved `asm fn` can only compute on its
arguments — it is not a hardware escape hatch. Literal 100%
Rattle bare-metal code therefore does not exist yet.

Chosen scope: **zero C, zero third-party code, all OS/userspace
logic in Rattle**, with only the unavoidable asm machine boundary
(`stub/stub.S`, `user/stub/user.S`) and backend-fixed slots listed
below. The compiler is unmodified. This is not claimed as literal
100% Rattle.

Build mechanism: Rattle's FFI image flow. `rattle imports`
produces `imports.o` (a `main` trampoline plus foreign-symbol
declarations); GNU `as`/`ld` link the asm stub and `imports.o`
into an image ELF; `rattle link --image` joins the Rattle program
into that image. Library crates (`core/os/access/heap/global/
alloc`, no `std`) are built by direct CLI steps
(`interface`/`bodies`/`object`), no Bazel needed. QEMU's
multiboot1 loader rejects ELF64, so `tools/wrap32.py` rewrites
only the ELF container headers to ELF32; kernel bytes are
unchanged.

## Kernel

- Core+alloc only; no `std`, no Linux syscall layer for tasks.
  Console, scheduler, processes, ramfs, network and syscall
  dispatch are Rattle (`kernel/src/*.rt`).
- Identity map 0–4 GiB (2 MiB pages, RWX). Kernel image at
  `0x100000`, main stack `[0x1800000, 0x2000000)`, arena from
  32 MiB: page bitmap bottom-up, mmap regions top-down.
- Graphical console: Bochs VBE 2048×1536 framebuffer, JetBrains
  Mono 2.304 (OFL) 20×40 glyphs rasterized into `kernel/src/font.rt`,
  ANSI SGR incl. 256-color/truecolor, VGA text fallback, serial
  mirror with ANSI stripped. Boot draws a centered lockup from
  `kernel/src/lockup.rt` (moose mark, `RattleOS` wordmark, caption).
- Networking (`kernel/src/net.rt`): e1000 polling driver,
  Ethernet/ARP/IPv4/ICMP/UDP, DHCP, DNS A records, TCP client
  (retransmit, window, in-order FIN, max 4 connections). Polling
  busy-waits stall timer ticks — a known tradeoff.
- The asm stub contains no OS logic: multiboot entry, long-mode
  setup, GDT/TSS, trap/syscall entry with stack switching, XSAVE
  handling, foreign-symbol trampolines, instruction primitives
  (port IO, `lidt`, MSR, `rdrand`, …), an early-boot handler used
  only until the Rattle runtime is up. It contains no user code. `pthread_getspecific`/`setspecific` and `mprotect` are
  implemented in asm because the Rattle export entry (`_enter`)
  itself calls them — a Rattle implementation would recurse.
  Trap context uses a dedicated kernel thread state for the same
  reason.

## Userspace

Ring3 processes on a native ABI: per-process page tables (kernel
identity mapping shared supervisor, 1 GiB user window at
`0x1_0000_0000`), ELF loader, process/fd tables, spawn/exec/wait,
native threads, hierarchical ramfs (2 MiB/file, per-process cwd).
A user fault kills only the process (exit code `128+vector`).
The user runtime `rattleos-rt` (`user/rt/`, core+alloc) wraps the
ABI; each program's asm stub only does entry, the `syscall`
instruction, and foreign-to-native forwarding.

Programs: `shell` (login shell + cube), `sh` (bash subset +
coreutils equivalents), `agent` (interactive coding agent + TLS 1.3),
`calc`, `hello`, `threads`, `bench`, `crash`, `execer`,
`netping`, `nethttp` — all Rattle. They are not embedded in the
kernel: `tools/mkinitramfs.py` packs them as `bin/<prog>` into a
ustar initramfs (proved ELFs from `proved/` for
bench/execer; the current shell and hello are packed from the
rebuilt unproved `build/user/shell.elf` and
`build/user/hello.elf`), QEMU passes it as a multiboot module
(`-initrd`), and the kernel unpacks it into the ramfs at boot.
Spawn/exec resolve names like a shell: bare names via `/bin`
(PATH), `./prog` and `/bin/prog` as paths.

### Native ABI (4096+)

Defined in `kernel/src/abi.rt`, mirrored in `user/rt/src/lib.rt`.

| Range | Calls |
|---|---|
| 4096–4130 | exit, thread_exit, console_write/read, open, read, write, close, list, remove, spawn, wait, getpid, thread_create/join, yield, sleep_ms, time_ms, date, mem_info, ps, sysinfo, power, fb_acquire, getspecific, setspecific, key_create, thread_self, thread_detach, mem_alloc/free, raw_mode, exec, fb_release, poll_key |
| 4131–4140 | net_info, net_ping, net_resolve, tcp_connect/send/recv/close, net_resolve_at, net_dhcp, random (CSPRNG via `rdrand`) |
| 4141–4151 | spawn_capture, capture_read, chdir, getcwd, kill, mkdir, stat, list2, wait_timeout, rename, isatty |

`spawn_capture` merges child stdout+stderr into a kernel capture
pipe (grandchildren inherit; 4 concurrent × 64 KiB) — this is
what lets agent observe command output for its bash tool.
`isatty` drives `--color=auto`, so captured
output stays plain text.

### Residual Linux-shaped slots (backend-fixed)

Without modifying the compiler these cannot be removed; they are
internal compatibility slots, not the userspace interface:
mmap 9, munmap 11, rt_sigaction 13, rt_sigprocmask 14, mremap
25, getrlimit 97, sysinfo 99, futex 202 (other small numbers
return -38); runtime foreign symbols `exit`/`mprotect`/
`pthread_*`; the argv/envp stack layout fabricated by the stubs;
early-boot asm answering those slots before `main`.

## agent, shell, TLS

- `bin/sh` (~2,900 lines): `; && ||`, pipes, redirection,
  heredoc, quoting, `$VAR`/`${VAR}`/`$?`, `$(...)`, glob, and
  coreutils equivalents (echo, printf, cat, ls, grep, sed, head,
  tail, wc, pwd, cd, mkdir, rm, cp, mv, touch, test, sort, uniq,
  cut, tr, …). Embedded programs run as external commands via
  capture. Unsupported syntax exits 2, unknown commands 127 —
  it does not pretend to be full bash (grep/sed patterns are
  literal, no control flow/functions/background).
- `agent` replicates the TUI and functional logic of [pi](https://github.com/earendil-works/pi):
  read/write/edit/bash plus grep/find/ls tools, a short system
  prompt (role, tools, guidelines, cwd), and the loop that runs
  tool calls and appends text tool results until a reply has no
  tool calls. Sessions append to `agent-session.jsonl` (id/parentId
  JSONL). Bare `agent` starts an interactive session and opens a
  full-screen TUI (startup header, transcript, editor, footer).
  That TUI is an in-progress Rattle replica of the pi interface.
  `agent <task>` runs one-shot. Mock and HTTPS
  (OpenAI-compatible) modes remain. Not implemented: extensions,
  compaction, session branching UI, multi-provider/streaming
  support.
- TLS 1.3 client in the agent crate: single suite
  `TLS_CHACHA20_POLY1305_SHA256` + X25519 + HKDF-SHA256, all
  primitives from scratch, X.509 chain verification to 30 built-in
  roots (incl. GTS R1/R3/R4), no insecure mode (a ramfs `ca.pem` only adds a trust
  anchor). It lives in the agent crate, not `rt`, because without
  `std` there is no `String` and `Vec<Drop>` fails to link in
  `rt`; a minimal shim plus fixed-capacity lists are used.

## Proof status

`bench`/`execer` carry proved verdicts (modulo
5 `rt` asm-boundary axioms, ELFs in `proved/`) and are packed
in the initramfs. The current `shell` and `hello` are unproved;
the previous proved ELFs remain in `proved/`. The kernel is unproved (67 open goals:
raw-pointer/cast goals, 9 `UnsafeCell` statics needing
hand-written separation-logic models, 22 unanswered function
goals). Everything else (network, TLS, agent, sh, console) is
unproved. Re-running the pipeline (`tools/proved/`) needs a
large-memory host — core theorem peaked at ~5.3 GiB RSS.

## Layout

```
kernel/src/   kernel (console, sched, proc, fs, net, syscall)
stub/         kernel asm machine boundary
user/rt/      rattleos-rt user runtime (core+alloc)
user/shell/   login shell and cube
user/sh/      bash-subset shell
user/agent/   coding agent and TLS 1.3
user/*/       hello, bench, calc, and the other user programs
proved/       proved ELFs and axioms
licenses/     JetBrains Mono license (OFL)
assets/       logo and lockup sources
tools/        build, run, and test
tests/        screenshots
docs/         this document
```

## Limitations

Single CPU, no SMP/disk/demand paging; user pages RWX, `mprotect`
is a no-op; ramfs 2 MiB/file, 64 entries; e1000 and TCP client
only, no IPv6/fragmentation/server; TLS single suite/group, no
HRR/resumption/client certs/revocation, simplified path
validation. Rattle is a research preview — not production-ready.
