#!/usr/bin/env python3
"""Boot RattleOS in QEMU, drive the shell over serial, assert markers,
take a screendump. Usage: test-qemu.py [kernel.elf] [logfile]"""
import os
import select
import socket
import subprocess
import sys
import time

KERNEL = sys.argv[1] if len(sys.argv) > 1 else "build/kernel.elf"
LOG = sys.argv[2] if len(sys.argv) > 2 else "tests/qemu-serial.log"
SHOT = "tests/screenshot.ppm"
MONITOR = "/tmp/rattleos-monitor.sock"

os.makedirs(os.path.dirname(LOG) or ".", exist_ok=True)
try:
    os.unlink(MONITOR)
except FileNotFoundError:
    pass

proc = subprocess.Popen(
    [
        "qemu-system-x86_64",
        "-m", "512",
        "-cpu", "max",
        "-kernel", KERNEL,
        "-initrd", "build/initramfs.tar",
        "-vga", "none",
        "-device", "VGA,rombar=0",
        "-serial", "stdio",
        "-display", "none",
        "-monitor", f"unix:{MONITOR},server,nowait",
        "-device", "isa-debug-exit,iobase=0x501,iosize=0x04",
        "-no-reboot",
    ],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
)

buf = b""
log = open(LOG, "wb")


def pump(timeout=0.2):
    global buf
    r, _, _ = select.select([proc.stdout], [], [], timeout)
    if r:
        chunk = os.read(proc.stdout.fileno(), 65536)
        if chunk:
            buf += chunk
            log.write(chunk)
            log.flush()
            return True
    return False


def wait_for(marker: bytes, timeout=30):
    deadline = time.time() + timeout
    while marker not in buf:
        if time.time() > deadline:
            raise AssertionError(
                f"timeout waiting for {marker!r}; got:\n{buf[-3000:].decode(errors='replace')}"
            )
        if proc.poll() is not None:
            pump(0.5)
            raise AssertionError(
                f"qemu exited ({proc.returncode}) waiting for {marker!r}; got:\n"
                f"{buf[-3000:].decode(errors='replace')}"
            )
        pump(0.2)


def send(line: str):
    proc.stdin.write(line.encode() + b"\n")
    proc.stdin.flush()


def command(line: str, marker: bytes, timeout=30):
    global buf
    buf = b""
    send(line)
    wait_for(marker, timeout)
    print(f"ok: {line!r} -> {marker!r}")
    # let the next prompt print before sending more (clean echo)
    if line != "shutdown":
        deadline = time.time() + 5
        while not buf.rstrip(b"\r\n").endswith(b"$") and time.time() < deadline:
            if not pump(0.2) and buf.rstrip().endswith(b"$"):
                break


try:
    wait_for(b"RattleOS: Rattle kernel starting", 30)
    print("ok: kernel starting")
    wait_for(b"rattleos", 30)
    wait_for(b"rattleos:~$ ", 30)
    print("ok: shell prompt")
    command("help", b"cube")
    command("echo hello-rattle", b"hello-rattle")
    command("ls", b"README")
    command("cat README", b"Welcome to RattleOS")
    command("write test.txt pure-rattle-works", b"wrote")
    command("cat test.txt", b"pure-rattle-works")
    command("mem", b"RAM total 511 MiB")
    command("ps", b"shell")
    command("ps", b"RING")
    command("uptime", b"up 0:00:")
    command("sysinfo", b"RattleOS 0.2.0 x86_64")
    command("sysinfo", b"ring3")
    command("run hello world", b"Hello, RattleOS")
    command("hello world", b"Hello, RattleOS")
    command("/bin/hello world", b"Hello, RattleOS")
    command("cd bin", b"/bin$ ")
    command("./hello world", b"Hello, RattleOS")
    command("cd /", b"~$ ")
    command("run threads", b"thread 3 sum=", 60)
    command("run bench", b"xorshift 50M iters", 60)
    command("run execer", b"via-exec", 60)
    command("run crash", b"killed: page fault", 60)
    command("echo still-alive", b"still-alive")
    command("threads", b"thread 3 sum=", 60)
    command("bench", b"xorshift 50M iters", 60)
    # color demo: PS1 prompt, colored ls/grep/diff in bin/sh
    command("ls", b"bin/")
    command("cd work", b"/work$ ")
    command("pwd", b"/work")
    command("run sh", b"rattleos:/work$ ")
    command("ls -la ..", b"README")
    command("ls /bin", b"agent")
    command("grep -n op calc.txt", b"op=sub")
    command("echo op=add > /tmp/calc2.txt", b"$ ")
    command("diff calc.txt /tmp/calc2.txt; echo diff-rc=$?", b"diff-rc=1")
    command("echo $TERM", b"xterm-256color")
    # screenshot of the graphical console (color)

    mon = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    mon.connect(MONITOR)
    mon.sendall(f"screendump {os.path.abspath(SHOT)}\n".encode())
    time.sleep(1)
    mon.close()
    print(f"ok: screendump {SHOT} exists={os.path.exists(SHOT)}")
    command("exit", b"rattleos:~$")
    command("cd /", b"~$ ")
    command("shutdown", b"shutting down", 15)
    rc = proc.wait(timeout=15)
    print(f"ok: qemu exited rc={rc} (isa-debug-exit 0x31 -> rc 0x63 expected)")
finally:
    if proc.poll() is None:
        proc.kill()
    log.close()
print("ALL TESTS PASSED")
