#!/usr/bin/env python3
"""Rewrite the kernel ELF64 container as ELF32 for QEMU -kernel.

QEMU's multiboot1 loader refuses ELF64 ("Cannot load x86-64 image,
give a 32bit one"), even though multiboot entry is 32-bit protected
mode and our entry stub immediately switches to long mode. The load
segments, entry point and every byte of kernel code are unchanged;
only the ELF header and program headers are rewritten in 32-bit form
(all segment addresses are below 4 GiB). Packaging only -- the OS
itself neither knows nor cares.
"""
import struct
import sys

src, dst = sys.argv[1], sys.argv[2]
data = bytearray(open(src, 'rb').read())
assert data[:4] == b'\x7fELF' and data[4] == 2, 'expected ELF64'
e_entry, = struct.unpack_from('<Q', data, 24)
e_phoff, = struct.unpack_from('<Q', data, 32)
e_phentsize, e_phnum = struct.unpack_from('<HH', data, 54)
segments = []
for i in range(e_phnum):
    p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = \
        struct.unpack_from('<IIQQQQQQ', data, e_phoff + i * e_phentsize)
    if p_type != 1:
        continue
    assert p_vaddr < 0x1_0000_0000 and p_memsz < 0x1_0000_0000
    segments.append((p_type, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz,
                     p_flags, p_align))

header_size = 52 + 32 * len(segments)
first_offset = min(s[1] for s in segments if s[4] > 0)
assert header_size <= first_offset, (header_size, first_offset)

out = bytearray(data)
out[:first_offset] = b'\0' * first_offset
# ELF32 header
out[0:4] = b'\x7fELF'
out[4] = 1  # ELFCLASS32
out[5] = 1  # little endian
out[6] = 1  # version
struct.pack_into('<HHIIIIIHHHHHH', out, 16,
                 2,          # ET_EXEC
                 3,          # EM_386 (multiboot entry is 32-bit)
                 1,          # version
                 e_entry,
                 52,         # phoff
                 0,          # shoff: no sections
                 0,          # flags
                 52,         # ehsize
                 32,         # phentsize
                 len(segments),
                 0, 0, 0)    # shentsize, shnum, shstrndx
for i, seg in enumerate(segments):
    struct.pack_into('<IIIIIIII', out, 52 + i * 32, *seg)
open(dst, 'wb').write(out)
print(f'wrapped {src} -> {dst}: {len(segments)} segments, entry {e_entry:#x}')
