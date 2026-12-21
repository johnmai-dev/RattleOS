#!/usr/bin/env python3
"""QEMU acceptance for agent on RattleOS: mock model uses the agent tools
(read, bash, edit, bash) to fix work/calc.txt, then a reply with no
tool calls ends the turn. Also checks the JSONL session file and a
few bin/sh features the agent bash tool relies on.
Usage: test-agent-qemu.py [os-dir]
Log: <os-dir>/tests/agent-mock.log
"""
import os, select, subprocess, sys, time

OS_DIR = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else
                         os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
KERNEL = os.path.join(OS_DIR, "build", "kernel32.elf")
subprocess.run([sys.executable, os.path.join(OS_DIR, "tools", "wrap32.py"),
                os.path.join(OS_DIR, "build", "kernel.elf"), KERNEL], check=True)
os.makedirs(os.path.join(OS_DIR, "tests"), exist_ok=True)


class Qemu:
    def __init__(self, log_path):
        self.proc = subprocess.Popen(
            ["qemu-system-x86_64", "-m", "512", "-cpu", "max", "-kernel", KERNEL, "-initrd", os.path.join(OS_DIR, "build", "initramfs.tar"),
             "-vga", "none", "-device", "VGA,rombar=0",
             "-serial", "stdio", "-display", "none",
             "-device", "isa-debug-exit,iobase=0x501,iosize=0x04", "-no-reboot"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.buf = b""
        self.log = open(log_path, "wb")

    def pump(self, timeout=0.2):
        r, _, _ = select.select([self.proc.stdout], [], [], timeout)
        if r:
            chunk = os.read(self.proc.stdout.fileno(), 65536)
            if chunk:
                self.buf += chunk
                self.log.write(chunk)
                self.log.flush()
                return True
        return False

    def wait_for(self, marker, timeout=60):
        deadline = time.time() + timeout
        while marker not in self.buf:
            if time.time() > deadline or self.proc.poll() is not None:
                raise AssertionError(f"timeout waiting {marker!r}; tail:\n"
                                     f"{self.buf[-3000:].decode(errors='replace')}")
            self.pump(0.2)
        self.buf = self.buf[self.buf.index(marker) + len(marker):]

    def send(self, line):
        self.proc.stdin.write(line.encode() + b"\n")
        self.proc.stdin.flush()

    def command(self, line, marker, timeout=60):
        self.buf = b""
        self.send(line)
        self.wait_for(marker, timeout)
        print(f"ok: {line!r} -> {marker!r}")

    def kill(self):
        if self.proc.poll() is None:
            self.proc.kill()


q = Qemu(os.path.join(OS_DIR, "tests", "agent-mock.log"))
try:
    q.wait_for(b"RattleOS: Rattle kernel starting", 30)
    q.wait_for(b"rattleos:~$ ", 30)
    q.command("ls", b"bin/agent")
    q.command("cat work/calc.txt", b"op=sub")
    q.buf = b""
    q.send("agent mock")
    for marker in [b"agent (RattleOS)", b"mode=mock",
                   b'read {"path":"calc.txt"}',
                   b"op=sub a=2 b=3 expect=5",
                   b'bash {"command":"calc"}',
                   b"calc: 2-3=-1 expect=5 FAIL",
                   b"Command exited with code 1",
                   b"edit ",
                   b"Successfully replaced text in calc.txt",
                   b"calc: 2+3=5 expect=5 PASS",
                   b"Done. calc.txt now uses op=add",
                   b"agent: done (5 model calls"]:
        q.wait_for(marker, 60)
        print(f"ok: agent marker {marker!r}")
    q.command("cat work/calc.txt", b"op=add a=2 b=3 expect=5")
    q.command("cat work/agent-session.jsonl", b'"parentId"')
    q.command("run sh echo hello | tr a-z A-Z", b"HELLO")
    q.command("shutdown", b"shutting down", 15)
    print(f"ok: qemu exited rc={q.proc.wait(timeout=15)}")
finally:
    q.kill()
print("ALL PI QEMU TESTS PASSED")
