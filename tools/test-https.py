#!/usr/bin/env python3
"""HTTPS integration test: local CA + fake OpenAI-compatible HTTPS
server on the host; guest agent does TLS 1.3 (cert verified against
ca.pem seeded into ramfs for this test build only) and fixes calc
via agent tool calls (read, edit, bash, final text reply).
The fs.rt seed patch is reverted and the tree rebuilt afterwards.
"""
import json, os, select, ssl, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TMP = "/tmp/rattleos-https-test"
os.makedirs(TMP, exist_ok=True)
def tool_reply(name, args, n):
    return {"role": "assistant", "content": "https fake model.",
            "tool_calls": [{"id": f"call_{n}", "type": "function",
                            "function": {"name": name,
                                         "arguments": json.dumps(args)}}]}


REPLIES = [
    tool_reply("read", {"path": "calc.txt"}, 1),
    tool_reply("edit", {"path": "calc.txt", "oldText": "op=sub",
                        "newText": "op=add"}, 2),
    tool_reply("bash", {"command": "cat calc.txt && calc"}, 3),
    {"role": "assistant", "content": "Done, self-check passes."},
]
state = {"i": 0}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        req = json.loads(body)
        assert req["model"] == "openai-fast", req
        # agent protocol: read/write/edit/bash/grep/find/ls tools
        names = [t["function"]["name"] for t in req["tools"]]
        assert names == ["read", "write", "edit", "bash", "grep",
                         "find", "ls"], names
        assert req["messages"][0]["role"] == "system", req
        if state["i"] > 0:
            roles = [m["role"] for m in req["messages"]]
            assert "tool" in roles, roles
            tool_msg = [m for m in req["messages"]
                        if m["role"] == "tool"][-1]
            assert isinstance(tool_msg["content"], str), tool_msg
        i = min(state["i"], len(REPLIES) - 1); state["i"] += 1
        resp = json.dumps({"choices": [{"message": REPLIES[i],
                                        "finish_reason": "tool_calls"}]}
                          ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(resp)))
        self.end_headers(); self.wfile.write(resp)

def sh(*args):
    subprocess.run(args, check=True, cwd=ROOT,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

# CA + server cert (SAN localhost)
if not os.path.exists(f"{TMP}/ca.pem"):
    sh("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
       "-keyout", f"{TMP}/ca.key", "-out", f"{TMP}/ca.pem", "-days", "2",
       "-subj", "/CN=RattleOS Test CA")
    sh("openssl", "req", "-newkey", "rsa:2048", "-nodes",
       "-keyout", f"{TMP}/srv.key", "-out", f"{TMP}/srv.csr",
       "-subj", "/CN=localhost")
    open(f"{TMP}/ext.cnf", "w").write("subjectAltName=DNS:localhost\n")
    sh("openssl", "x509", "-req", "-in", f"{TMP}/srv.csr", "-CA", f"{TMP}/ca.pem",
       "-CAkey", f"{TMP}/ca.key", "-CAcreateserial", "-out", f"{TMP}/srv.pem",
       "-days", "2", "-extfile", f"{TMP}/ext.cnf")

fs_path = os.path.join(ROOT, "kernel/src/fs.rt")
orig = open(fs_path).read()
ca = open(f"{TMP}/ca.pem").read()
escaped = ca.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
seed = (f'    init_entry(&mut all[8], KIND_FILE, b"ca.pem", '
        f'b"{escaped}");\n')
assert 'all[7]' in orig
anchor = '    init_entry(&mut all[5], KIND_DIR, b"tmp", b"");\n'
patched = orig.replace(anchor, anchor + seed, 1)
assert patched != orig
try:
    open(fs_path, "w").write(patched)
    sh("./tools/build.sh")
    sh(sys.executable, "tools/wrap32.py", "build/kernel.elf", "build/kernel32.elf")
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(f"{TMP}/srv.pem", f"{TMP}/srv.key")
    srv = HTTPServer(("127.0.0.1", 18443), H)
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    p = subprocess.Popen(
        ["qemu-system-x86_64", "-m", "512", "-cpu", "max",
         "-vga", "none", "-device", "VGA,rombar=0", "-kernel",
         "build/kernel32.elf", "-initrd", "build/initramfs.tar",
         "-serial", "stdio", "-display", "none",
         "-device", "isa-debug-exit,iobase=0x501,iosize=0x04", "-no-reboot",
         "-netdev", "user,id=n0", "-device", "e1000,netdev=n0"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, cwd=ROOT)
    out = b""; sent = False; start = time.time()
    log = open(os.path.join(ROOT, "tests/agent-https.log"), "wb")
    while time.time() - start < 240:
        r, _, _ = select.select([p.stdout], [], [], 1)
        if r:
            chunk = os.read(p.stdout.fileno(), 4096)
            if not chunk: break
            out += chunk; log.write(chunk); log.flush()
            if not sent and b"$ " in out:
                p.stdin.write(b"agent https:10.0.2.2:18443:localhost\n")
                p.stdin.flush(); sent = True
            if b"agent: done" in out or b"agent: model error" in out:
                time.sleep(1); break
    try:
        p.stdin.write(b"cat work/calc.txt\nshutdown\n"); p.stdin.flush()
        p.wait(timeout=15)
    except Exception:
        p.kill()
    log.close(); srv.shutdown()
    for marker in [b"TLS ok", b"HTTP 200", b"read ",
                   b"Successfully replaced text in calc.txt",
                   b"calc: 2+3=5 expect=5 PASS",
                   b"agent: done", b"op=add"]:
        ok = marker in out
        print(f"{'ok' if ok else 'FAIL'}: {marker!r}")
        assert ok, out[-3000:]
    print("ALL HTTPS TESTS PASSED")
finally:
    open(fs_path, "w").write(orig)
    sh("./tools/build.sh")
    sh(sys.executable, "tools/wrap32.py", "build/kernel.elf", "build/kernel32.elf")
    print("tree restored + rebuilt")
