#!/usr/bin/env python3
"""Bundle an Apple Silicon Homebrew QEMU into a relocatable runtime.

The bottles must already be downloaded as <formula>.tar.gz. Mach-O load
commands that point at @@HOMEBREW_PREFIX@@ are rewritten to the bundled
lib directory. System libraries stay on the Mac.
"""
from __future__ import annotations

import os
import shutil
import struct
import sys
import tarfile

MH_MAGIC_64 = 0xFEEDFACF
LC_REQ_DYLD = 0x80000000
LC_LOAD_DYLIB = 0xC
LC_LOAD_WEAK_DYLIB = LC_REQ_DYLD | 0x18
LC_REEXPORT_DYLIB = LC_REQ_DYLD | 0x1F
LC_ID_DYLIB = 0xD
LC_RPATH = LC_REQ_DYLD | 0x1C
DYLIB_CMDS = {LC_LOAD_DYLIB, LC_LOAD_WEAK_DYLIB, LC_REEXPORT_DYLIB, LC_ID_DYLIB}


def is_system(path: str) -> bool:
    return path.startswith("/System/") or path.startswith("/usr/lib/")


def is_bundled(path: str) -> bool:
    return (
        path == "@executable_path"
        or path == "@loader_path"
        or path.startswith("@executable_path/")
        or path.startswith("@loader_path/")
    )


def read_commands(data: bytes):
    magic, = struct.unpack_from("<I", data, 0)
    if magic != MH_MAGIC_64:
        raise SystemExit(f"not a 64-bit Mach-O: magic {magic:#x}")
    ncmds, = struct.unpack_from("<I", data, 16)
    off = 32
    cmds = []
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", data, off)
        name = None
        if cmd in DYLIB_CMDS or cmd == LC_RPATH:
            name_off, = struct.unpack_from("<I", data, off + 8)
            name = data[off + name_off:off + cmdsize].split(b"\0", 1)[0].decode()
        cmds.append((off, cmd, cmdsize, name))
        off += cmdsize
    return cmds


def deps_of(path: str):
    data = open(path, "rb").read()
    out = []
    for _off, cmd, _size, name in read_commands(data):
        if cmd in (LC_LOAD_DYLIB, LC_LOAD_WEAK_DYLIB, LC_REEXPORT_DYLIB) and name:
            out.append(name)
    return out


def install_name(path: str):
    data = open(path, "rb").read()
    for _off, cmd, _size, name in read_commands(data):
        if cmd == LC_ID_DYLIB and name:
            return name
    return None


def rpaths_of(path: str):
    data = open(path, "rb").read()
    return [name for _off, cmd, _size, name in read_commands(data) if cmd == LC_RPATH and name]


def make_writable(path: str):
    os.chmod(path, 0o755)


def rewrite(path: str, replacements: dict, rpath_replacement: str | None = None):
    make_writable(path)
    data = bytearray(open(path, "rb").read())
    changed = False
    for off, cmd, cmdsize, name in read_commands(data):
        new = None
        if cmd in DYLIB_CMDS and name and name in replacements:
            new = replacements[name]
        elif cmd == LC_RPATH and name and rpath_replacement and not is_bundled(name) and not is_system(name):
            new = rpath_replacement
        if new is None:
            continue
        encoded = new.encode()
        name_off, = struct.unpack_from("<I", data, off + 8)
        room = cmdsize - name_off
        if len(encoded) + 1 > room:
            raise SystemExit(f"{path}: cannot fit {encoded!r} into {room} bytes for {name}")
        start = off + name_off
        data[start:off + cmdsize] = b"\0" * room
        data[start:start + len(encoded)] = encoded
        changed = True
    if changed:
        open(path, "wb").write(data)
    make_writable(path)


def extract_bottles(bottle_dir: str, dest: str):
    if os.path.exists(dest):
        shutil.rmtree(dest)
    os.makedirs(dest)
    for name in sorted(os.listdir(bottle_dir)):
        if not name.endswith(".tar.gz"):
            continue
        with tarfile.open(os.path.join(bottle_dir, name)) as tar:
            tar.extractall(dest, filter="data")


def index_files(root: str):
    found = {}
    for dirpath, _dirs, files in os.walk(root):
        for filename in files:
            found.setdefault(filename, []).append(os.path.join(dirpath, filename))
    return found


def find_lib(index, dep: str) -> str:
    base = os.path.basename(dep)
    matches = index.get(base) or []
    if not matches:
        raise SystemExit(f"missing library for {dep}")
    # Prefer a real dylib over a symlink target name collision.
    matches.sort(key=lambda p: (0 if "/lib/" in p else 1, len(p)))
    return matches[0]


def drop_qemu_window_prefix(path: str):
    """Make the Cocoa window title the guest name, without the QEMU prefix."""
    make_writable(path)
    data = bytearray(open(path, "rb").read())
    marker = b"QEMU %s\x00QEMU\x00(cocoa) can't create a view"
    offset = data.find(marker)
    if offset < 0:
        raise SystemExit("cocoa window title string is missing")
    # Keep the string length: "%s" plus padding NULs, then the original terminator.
    data[offset:offset + 7] = b"%s\x00\x00\x00\x00\x00"
    open(path, "wb").write(data)
    make_writable(path)


def external_refs(path: str):
    leftover = []
    for dep in deps_of(path):
        if not is_system(dep) and not is_bundled(dep):
            leftover.append(dep)
    ident = install_name(path)
    if ident and not is_system(ident) and not is_bundled(ident):
        leftover.append(ident)
    for rpath in rpaths_of(path):
        if not is_system(rpath) and not is_bundled(rpath):
            leftover.append(rpath)
    return leftover


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: bundle-qemu.py BOTTLE_DIR OUTPUT_DIR")
    bottle_dir, out_dir = sys.argv[1], sys.argv[2]
    extract_root = out_dir + ".extract"
    extract_bottles(bottle_dir, extract_root)
    index = index_files(extract_root)

    qemu_bins = index.get("qemu-system-x86_64") or []
    if not qemu_bins:
        raise SystemExit("qemu-system-x86_64 is not in the bottles")
    qemu_bin = qemu_bins[0]
    qemu_prefix = qemu_bin.split("/bin/")[0]

    if os.path.exists(out_dir):
        shutil.rmtree(out_dir)
    bin_dir = os.path.join(out_dir, "bin")
    lib_dir = os.path.join(out_dir, "lib")
    share_dir = os.path.join(out_dir, "share", "qemu")
    os.makedirs(bin_dir)
    os.makedirs(lib_dir)
    qemu_dst = os.path.join(bin_dir, "qemu-system-x86_64")
    shutil.copy2(qemu_bin, qemu_dst)
    make_writable(qemu_dst)

    src_share = os.path.join(qemu_prefix, "share", "qemu")
    if not os.path.isdir(src_share):
        raise SystemExit("qemu firmware directory is missing")
    shutil.copytree(src_share, share_dir)

    needed = []
    seen = set()
    pending_src = [qemu_bin]
    while pending_src:
        src = pending_src.pop()
        for dep in deps_of(src):
            if is_system(dep):
                continue
            base = os.path.basename(dep)
            if base in seen:
                continue
            seen.add(base)
            lib_src = find_lib(index, dep)
            # Follow symlink bottles to the real file.
            lib_src = os.path.realpath(lib_src)
            dst = os.path.join(lib_dir, base)
            shutil.copy2(lib_src, dst)
            make_writable(dst)
            pending_src.append(lib_src)
            needed.append(base)

    # Rewrite the executable and every copied library.
    exe_repl = {}
    for dep in deps_of(qemu_bin):
        if not is_system(dep):
            exe_repl[dep] = "@executable_path/../lib/" + os.path.basename(dep)
    rewrite(qemu_dst, exe_repl, "@executable_path/../lib")
    drop_qemu_window_prefix(qemu_dst)

    for base in needed:
        dst = os.path.join(lib_dir, base)
        # The copied file still has the original bottle load commands.
        repl = {}
        for dep in deps_of(dst):
            if not is_system(dep):
                repl[dep] = "@loader_path/" + os.path.basename(dep)
        ident = install_name(dst)
        if ident and not is_system(ident):
            repl[ident] = "@loader_path/" + base
        rewrite(dst, repl, "@loader_path")
        leftover = external_refs(dst)
        if leftover:
            raise SystemExit(f"{base} still has external libraries: {leftover}")

    leftover = external_refs(qemu_dst)
    if leftover:
        raise SystemExit(f"qemu still has external libraries: {leftover}")

    print(f"bundled qemu-system-x86_64 with {len(needed)} libraries")
    shutil.rmtree(extract_root)


if __name__ == "__main__":
    main()
