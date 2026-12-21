#!/usr/bin/env python3
"""Fill the user-stub thread-exit slots with runtime symbol addresses.

The stub is linked before the Rattle runtime, and the runtime symbols sit
too far away for a PC-relative reference from the stub. After rattle link,
write _thread_key and _end_thread into the slots the exit trampoline reads.
"""
import struct
import subprocess
import sys


def symbols(path):
    out = subprocess.check_output(["nm", path], text=True)
    found = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3:
            found[parts[2]] = int(parts[0], 16)
    return found


def load_segments(data):
    e_phoff = struct.unpack_from("<Q", data, 32)[0]
    e_phentsize, e_phnum = struct.unpack_from("<HH", data, 54)
    segs = []
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        p_type, _flags, p_offset, p_vaddr, _paddr, p_filesz, _memsz, _align = struct.unpack_from(
            "<IIQQQQQQ", data, off
        )
        if p_type == 1:
            segs.append((p_vaddr, p_offset, p_filesz))
    return segs


def file_offset(segs, va):
    for vaddr, offset, filesz in segs:
        if vaddr <= va < vaddr + filesz:
            return offset + (va - vaddr)
    raise SystemExit(f"virtual address {va:#x} is not in a file-backed segment")


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: patch-thread-exit.py <elf>")
    path = sys.argv[1]
    syms = symbols(path)
    needed = (
        "_thread_key",
        "_end_thread",
        "rattleos_thread_key_slot",
        "rattleos_end_thread_slot",
    )
    missing = [name for name in needed if name not in syms]
    if missing:
        raise SystemExit(f"{path}: missing symbols: {', '.join(missing)}")
    data = bytearray(open(path, "rb").read())
    segs = load_segments(data)
    for slot, target in (
        ("rattleos_thread_key_slot", "_thread_key"),
        ("rattleos_end_thread_slot", "_end_thread"),
    ):
        off = file_offset(segs, syms[slot])
        struct.pack_into("<Q", data, off, syms[target])
    open(path, "wb").write(data)


if __name__ == "__main__":
    main()
