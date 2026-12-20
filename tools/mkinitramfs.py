#!/usr/bin/env python3
"""Pack the user programs into build/initramfs.tar (ustar).

The kernel unpacks this multiboot module (QEMU -initrd) into the
ramfs at boot, so programs are real files: /bin/shell, /bin/hello,
/bin/agent, ... The proved-verdict ELFs from proved/ are used for
bench/execer when present. shell and hello are packed from
build/user/*.elf after their source changed (unproved until
a new verdict). The rest come from build/user/.
Usage: mkinitramfs.py [output]
"""
import hashlib
import io
import os
import sys
import tarfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build", "initramfs.tar")
PROGRAMS = ["shell", "hello", "threads", "bench", "crash", "execer",
            "agent", "mcpserve", "calc", "netping", "nethttp", "sh"]
PROVED = {"bench", "execer"}

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with tarfile.open(OUT, "w", format=tarfile.USTAR_FORMAT) as tar:
    info = tarfile.TarInfo("bin")
    info.type = tarfile.DIRTYPE
    info.mode = 0o755
    info.mtime = 0
    tar.addfile(info)
    for prog in PROGRAMS:
        proved = os.path.join(ROOT, "proved", f"{prog}-proved.elf")
        plain = os.path.join(ROOT, "build", "user", f"{prog}.elf")
        src = proved if prog in PROVED and os.path.exists(proved) else plain
        data = open(src, "rb").read()
        info = tarfile.TarInfo(f"bin/{prog}")
        info.size = len(data)
        info.mode = 0o755
        info.mtime = 0
        tar.addfile(info, io.BytesIO(data))
        print(f"bin/{prog}: {len(data)} bytes from {os.path.relpath(src, ROOT)}")
    ext = (
        b'registerCommand("greet", "text(\\"Hello, RattleOS\\");");\n'
        b'registerTool("stamp", "return \\"stamped\\";");\n'
    )
    info = tarfile.TarInfo("work/extensions/greet.js")
    info.size = len(ext)
    info.mode = 0o644
    info.mtime = 0
    tar.addfile(info, io.BytesIO(ext))
    print(f"work/extensions/greet.js: {len(ext)} bytes")

data = open(OUT, "rb").read()
print(f"{OUT}: {len(data)} bytes sha256={hashlib.sha256(data).hexdigest()}")
