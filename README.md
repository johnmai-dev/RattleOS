<div align="center">

<img src="assets/logo-clay-eye.png" height="180" alt="RattleOS moose logo">

<h1>RattleOS</h1>

A from-scratch operating system, written in Rattle.

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

</div>

![RattleOS boot screen](tests/screenshot.png)

> Research preview. Contributions of any kind are welcome.

A from-scratch x86-64 operating system written in
[Rattle](https://github.com/anthropics/rattle) — kernel, ring3
userspace, shell, network stack and TLS 1.3, all Rattle,
booted by QEMU via multiboot1, with user programs
in an initramfs module.

**Zero C, zero third-party code, no std, no Linux ABI.** The only
non-Rattle authored code is two asm machine-boundary stubs
(`stub/stub.S`, `user/stub/user.S`).

## Features

- Ring3 processes on a native syscall ABI (4096+): per-process page
  tables, ELF loader, spawn/exec/wait, threads, hierarchical ramfs.
  User programs are real files (`/bin/hello`, `/bin/pi`, ...) unpacked
  from an initramfs tar passed as a multiboot module; the kernel
  image contains no user code. `hello`, `./hello` and `/bin/hello`
  all run. A user fault kills only the process.
- Graphical console: 2048×1536 framebuffer, JetBrains Mono 20×40
  glyphs (OFL), ANSI SGR incl. 256-color/truecolor, bash-style
  colored prompt. Boot draws a centered lockup: clay moose outline
  with a white eye, clay `Rattle` and white `OS`, and the caption
  `a from-scratch operating system, written in Rattle`.
- `bin/sh`: bash-subset shell + coreutils equivalents (grep, sed,
  pipes, redirection, heredoc, glob), all Rattle.
- Networking: e1000 driver, Ethernet/ARP/IPv4/ICMP/UDP, DHCP, DNS,
  TCP client. TLS 1.3 client (ChaCha20-Poly1305 + X25519, X.509
  chain verification to built-in roots, no insecure mode).
- Partly proved: `hello`/`bench`/`execer` carry Rattle
  proved verdicts (ELFs + axioms in `proved/`), modulo exactly
  5 axioms, all in the user runtime's asm machine boundary
  (`rt::asm_syscall`, `rt::asm_rt_argc`,
  `rt::asm_thread_exit_addr`, `rt::asm_rt_arg_copy`,
  `rt::asm_poke32`) — no axiom for Rattle logic code. The
  current `shell` source changed (help text) and the initramfs
  packs the rebuilt unproved `shell.elf`; the previous proved
  shell ELF remains in `proved/` as the last matching verdict.
  The kernel itself is **unproved** (67 open goals); do not call
  it proved.
  Not literal 100% Rattle — asm boundary and backend-fixed slots
  remain (see [docs/design.md](docs/design.md)).
- Also included: a native [pi](https://github.com/earendil-works/pi)
  coding-agent user program reimplemented from scratch in Rattle
  (read/write/edit/bash/grep/find/ls tools, short system prompt,
  loop until a reply has no tool calls, JSONL session). Start it
  with `pi` for an interactive session; config comes from ramfs
  `/etc/pi.cfg`. Interactive `pi` opens a full-screen TUI with a
  startup header, transcript, editor, and footer. That TUI is an
  in-progress Rattle port, not a finished upstream pi interface.
  Extensions, compaction, and session branching UI are not
  implemented.

## Quick start

Needs QEMU, GNU binutils, Python 3, a Rattle compiler and the
Rattle library sources. There is no official compiler binary;
the reproducible community build
`CS21B043/rattle-bench` release `rattle-3237c1496`
(`rattle-3237c1496-x86_64-linux.tar.zst`, archive SHA-256
`05c736b8…af8d`, binary SHA-256 `f33002fb…47e0` — consistent
with independent bootstraps, not an official signature) and a
sparse checkout of
[anthropics/rattle](https://github.com/anthropics/rattle) at
`3237c1496bb7566637d2bacf51c67d8c984d4e56` (`rattle/library`)
are what the build expects.

```bash
export RATTLE_BIN=/path/to/rattle
export RATTLE_SRC=/path/to/rattle-src   # checkout with rattle/library
./tools/build.sh        # -> build/kernel.elf + build/initramfs.tar
./tools/run-qemu.sh     # QEMU -kernel kernel32.elf -initrd initramfs.tar
```

Try `help`, `ls /bin`, `hello`, `cube`, `pi`, `nethttp`.
`pi` opens an interactive session and talks to the provider in
`/etc/pi.cfg` (Pollinations by default, no key). For DeepSeek,
edit ramfs `/etc/pi.cfg` in the running OS (runtime only, the key
is not in the image): `provider=deepseek`,
`base_url=https://api.deepseek.com`, `model=deepseek-chat`
(or `deepseek-reasoner`), `api_key=<your key>`, then `pi`.
Release assets boot the same way: `qemu-system-x86_64 -m 512
-cpu max -kernel kernel32.elf -initrd initramfs.tar -serial stdio`.
Tests: `tools/test-qemu.py`, `tools/test-net.py`,
`tools/test-pi-qemu.py`, `tools/test-https.py`.

## Layout

```
kernel/src/   kernel (console, sched, proc, fs, net, syscall, ...)
stub/         kernel asm machine boundary
user/rt/      rattleos-rt user runtime (core+alloc)
user/shell/   ring3 shell + cube        user/sh/    bash-subset shell
user/pi/      pi coding agent + TLS 1.3  user/*/     hello, bench, ...
proved/       proved ELFs + axioms      licenses/   font license (OFL)
assets/       logo-clay-eye.png, lockup-preview.png, mascot-reference.png,
              mascot.svg / mascot.png
tools/        build / run / test, gen_lockup.py, gen_font.py
tests/        screenshots
docs/         design.md (architecture + ABI)
```

Details: [docs/design.md](docs/design.md)

Contributing: all OS/userspace logic in Rattle (no C, no
third-party code, no std, no new asm without discussion); keep
proof status honest (no axioms for Rattle logic); build and run
the QEMU tests before submitting.

## Limitations

Single CPU, no SMP/disk/demand paging; user pages RWX; ramfs
2 MiB/file; e1000 + TCP client only; TLS single suite/group, no
revocation checking. Rattle itself is a research preview — not
production-ready.

## License

Apache-2.0 ([LICENSE](LICENSE)), matching upstream Rattle.
Console font glyphs are rasterized from JetBrains Mono 2.304
(SIL OFL 1.1, [licenses/](licenses/)).
