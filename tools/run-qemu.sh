#!/bin/bash
# Boot RattleOS in QEMU: kernel via multiboot1 -kernel (ELF32
# container wrap, QEMU rejects ELF64), user programs via -initrd
# initramfs module unpacked into the ramfs (/bin/*).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 tools/wrap32.py build/kernel.elf build/kernel32.elf
exec qemu-system-x86_64 -m 512 -cpu max \
  -vga none -device VGA,rombar=0 \
  -kernel build/kernel32.elf -initrd build/initramfs.tar \
  -serial stdio \
  -netdev user,id=n0 -device e1000,netdev=n0 \
  -device isa-debug-exit,iobase=0x501,iosize=0x04 \
  -no-reboot "$@"
