#!/usr/bin/env python3
"""Pack the user programs into build/initramfs.tar (ustar).

The kernel unpacks this multiboot module (QEMU -initrd) into the
ramfs at boot, so programs are real files: /bin/shell, /bin/hello,
/bin/agent, ... Every program is packed from build/user/*.elf.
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
            "agent", "mcpserve", "calc", "netping", "nethttp", "ping",
            "curl", "sh", "bob", "bobmcp", "desktop",
            "edit", "calculator", "view", "monitor", "settings", "clock",
            "chromif"]

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with tarfile.open(OUT, "w", format=tarfile.USTAR_FORMAT) as tar:
    info = tarfile.TarInfo("bin")
    info.type = tarfile.DIRTYPE
    info.mode = 0o755
    info.mtime = 0
    tar.addfile(info)
    for prog in PROGRAMS:
        src = os.path.join(ROOT, "build", "user", f"{prog}.elf")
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
    ppm_path = os.path.join(ROOT, "build", "moose.ppm")
    try:
        from PIL import Image
        src = Image.open(os.path.join(ROOT, "assets", "mascot-reference.png")).convert("RGB")
        src.thumbnail((200, 160))
        raw = src.tobytes()
        header = f"P6\n{src.size[0]} {src.size[1]}\n255\n".encode("ascii")
        data = header + raw
        open(ppm_path, "wb").write(data)
        info = tarfile.TarInfo("work/moose.ppm")
        info.size = len(data)
        info.mode = 0o644
        info.mtime = 0
        tar.addfile(info, io.BytesIO(data))
        print(f"work/moose.ppm: {len(data)} bytes")
    except Exception as exc:
        print(f"work/moose.ppm skipped: {exc}")
    font = os.path.join(ROOT, "build", "cjk.font")
    if os.path.exists(font):
        data = open(font, "rb").read()
        info = tarfile.TarInfo("etc/cjk.font")
        info.size = len(data)
        info.mode = 0o644
        info.mtime = 0
        tar.addfile(info, io.BytesIO(data))
        print(f"etc/cjk.font: {len(data)} bytes")

data = open(OUT, "rb").read()
print(f"{OUT}: {len(data)} bytes sha256={hashlib.sha256(data).hexdigest()}")
