#!/usr/bin/env python3
"""Download the Apple Silicon Homebrew bottles needed to bundle QEMU."""
import hashlib
import json
import os
import sys
import urllib.request

ARCH = "arm64_sequoia"


def formula(name: str):
    with urllib.request.urlopen(f"https://formulae.brew.sh/api/formula/{name}.json") as response:
        return json.load(response)


def bottle_repo(url: str) -> str:
    # https://ghcr.io/v2/homebrew/core/<repo>/blobs/sha256:...
    marker = "/v2/"
    start = url.index(marker) + len(marker)
    end = url.index("/blobs/", start)
    return url[start:end]


def token_for(repo: str) -> str:
    request = urllib.request.Request(
        f"https://ghcr.io/token?service=ghcr.io&scope=repository:{repo}:pull"
    )
    with urllib.request.urlopen(request) as response:
        return json.load(response)["token"]


def download(url: str, dest: str, expected: str):
    if os.path.exists(dest) and hashlib.sha256(open(dest, "rb").read()).hexdigest() == expected:
        print(f"cached {os.path.basename(dest)}")
        return
    print(f"download {os.path.basename(dest)}")
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token_for(bottle_repo(url))}"})
    with urllib.request.urlopen(request) as response, open(dest, "wb") as out:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
    got = hashlib.sha256(open(dest, "rb").read()).hexdigest()
    if got != expected:
        raise SystemExit(f"SHA mismatch for {dest}")


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: fetch-qemu-bottles.py BOTTLE_DIR")
    bottle_dir = sys.argv[1]
    os.makedirs(bottle_dir, exist_ok=True)

    seen = set()
    order = []

    def walk(name: str):
        if name in seen:
            return
        seen.add(name)
        data = formula(name)
        for dep in data.get("dependencies") or []:
            walk(dep)
        order.append(name)

    walk("qemu")
    for name in order:
        data = formula(name)
        files = ((data.get("bottle") or {}).get("stable") or {}).get("files") or {}
        if ARCH not in files:
            print(f"skip {name}: no {ARCH} bottle")
            continue
        info = files[ARCH]
        dest = os.path.join(bottle_dir, f"{name}.tar.gz")
        download(info["url"], dest, info["sha256"])
    print(f"bottles ready in {bottle_dir}")


if __name__ == "__main__":
    main()
