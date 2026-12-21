#!/usr/bin/env python3
"""Boot RattleOS with an e1000 on QEMU user networking, drive the
shell over serial, assert DHCP/ICMP/DNS/TCP-HTTP markers.
A host HTTP server on 127.0.0.1:18080 is reachable from the guest
as 10.0.2.2:18080 (slirp host alias).
Usage: test-net.py [kernel32.elf] [logfile]
"""
import http.server
import os
import select
import subprocess
import sys
import threading
import time

KERNEL = sys.argv[1] if len(sys.argv) > 1 else "build/kernel32.elf"
LOG = sys.argv[2] if len(sys.argv) > 2 else "tests/qemu-net.log"


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"A" * 100000 if self.path == "/big" else b"hello from host\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 18080), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()

os.makedirs(os.path.dirname(LOG) or ".", exist_ok=True)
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
        "-device", "isa-debug-exit,iobase=0x501,iosize=0x04",
        "-netdev", "user,id=n0",
        "-device", "e1000,netdev=n0",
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


def wait_for(marker: bytes, timeout=60):
    deadline = time.time() + timeout
    while marker not in buf:
        if time.time() > deadline:
            raise AssertionError(
                f"timeout waiting for {marker!r}; got:\n"
                f"{buf[-3000:].decode(errors='replace')}"
            )
        if proc.poll() is not None:
            pump(0.5)
            raise AssertionError(
                f"qemu exited ({proc.returncode}) waiting for {marker!r}; got:\n"
                f"{buf[-3000:].decode(errors='replace')}"
            )
        pump(0.2)


def command(line: str, marker: bytes, timeout=60):
    global buf
    buf = b""
    proc.stdin.write(line.encode() + b"\n")
    proc.stdin.flush()
    wait_for(marker, timeout)
    return buf


try:
    wait_for(b"dhcp ip=10.0.2.15", 60)
    print("DHCP OK")
    wait_for(b"shell spawned", 30)
    time.sleep(1)
    command("run netping", b"netping: 3/3 replies")
    print("PING GATEWAY OK")
    command("run ping -c 3", b"3 received")
    print("PING CMD OK")
    out = command("run nethttp 10.0.2.2:18080/hello", b"bytes received")
    assert b"200" in out and b"hello from host" in out, out[-2000:]
    print("TCP HTTP HOST OK")
    out = command("run curl http://10.0.2.2:18080/hello", b"hello from host")
    assert b"hello from host" in out, out[-2000:]
    print("CURL HTTP HOST OK")
    out = command("run nethttp 10.0.2.2:18080/big", b"bytes received", timeout=90)
    assert b"A" * 1000 in out
    total = int(out.split(b"nethttp: ")[-1].split(b" bytes")[0])
    assert total > 100000, total
    print("TCP BIG TRANSFER OK", total)
    # DNS via slirp resolver (10.0.2.3); external reachability of the
    # sandbox may vary, so record but do not fail the suite on it.
    assert b"dns parser selftest ok" in open(LOG,"rb").read()
    print("DNS PARSER SELFTEST OK")
    # External DNS through slirp (10.0.2.3): record outcome either way.
    buf = b""
    proc.stdin.write(b"run nethttp example.com\n")
    proc.stdin.flush()
    try:
        wait_for(b"bytes received", timeout=30)
        print("DNS EXTERNAL OK")
    except AssertionError:
        print("DNS EXTERNAL NOT VERIFIED (slirp resolver, see log)")
        wait_for(b"rattleos:~$", timeout=30)
    command("shutdown", b"shutdown", timeout=15)
    proc.wait(timeout=15)
    print("ALL NET TESTS PASSED")
finally:
    if proc.poll() is None:
        proc.kill()
    server.shutdown()
