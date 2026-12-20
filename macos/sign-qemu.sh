#!/bin/bash
# Ad-hoc sign the bundled QEMU Mach-O files.
# Rewriting Homebrew load commands invalidates the original signatures, and
# Apple Silicon macOS kills a process whose code signature does not match.
# Usage: macos/sign-qemu.sh QEMU_RUNTIME_DIR
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
qemu_dir="${1:-}"
if [[ -z "$qemu_dir" || ! -d "$qemu_dir" ]]; then
  echo "usage: macos/sign-qemu.sh QEMU_RUNTIME_DIR" >&2
  exit 2
fi

RCODESIGN_VERSION=0.29.0
cache="${RCODESIGN_CACHE:-$root/macos/.rcodesign}"

ensure_rcodesign() {
  local arch sha url tarball bin
  case "$(uname -m)" in
    x86_64)
      arch=x86_64
      sha=dbe85cedd8ee4217b64e9a0e4c2aef92ab8bcaaa41f20bde99781ff02e600002
      ;;
    aarch64|arm64)
      arch=aarch64
      sha=4af92c87ddf52f5f2d1258a3b4e56c7dcb8f1b2468df744976c5f139e031961f
      ;;
    *)
      echo "no pinned rcodesign for $(uname -m)" >&2
      exit 1
      ;;
  esac
  bin="$cache/apple-codesign-$RCODESIGN_VERSION-$arch-unknown-linux-musl/rcodesign"
  if [[ -x "$bin" ]]; then
    printf '%s\n' "$bin"
    return 0
  fi
  mkdir -p "$cache"
  tarball="$cache/apple-codesign-$RCODESIGN_VERSION-$arch-unknown-linux-musl.tar.gz"
  url="https://github.com/indygreg/apple-platform-rs/releases/download/apple-codesign/$RCODESIGN_VERSION/apple-codesign-$RCODESIGN_VERSION-$arch-unknown-linux-musl.tar.gz"
  if [[ ! -f "$tarball" ]] || [[ "$(sha256sum "$tarball" | awk '{print $1}')" != "$sha" ]]; then
    echo "download rcodesign $RCODESIGN_VERSION" >&2
    curl -fsSL --retry 3 -o "$tarball" "$url"
  fi
  echo "$sha  $tarball" | sha256sum -c - >/dev/null
  tar -xzf "$tarball" -C "$cache"
  if [[ ! -x "$bin" ]]; then
    echo "rcodesign is missing after extract" >&2
    exit 1
  fi
  printf '%s\n' "$bin"
}

sign_one() {
  local path="$1"
  if command -v codesign >/dev/null 2>&1; then
    codesign --force --sign - --timestamp=none "$path" >/dev/null
  else
    "$RCODESIGN" sign "$path" >/dev/null
  fi
}

if ! command -v codesign >/dev/null 2>&1; then
  RCODESIGN="$(ensure_rcodesign)"
fi

signed=0
while IFS= read -r path; do
  [[ -n "$path" ]] || continue
  sign_one "$path"
  signed=$((signed + 1))
done < <(python3 - "$qemu_dir" <<'PY'
import os, sys
root = sys.argv[1]
magics = {
    b"\xfe\xed\xfa\xce",
    b"\xce\xfa\xed\xfe",
    b"\xfe\xed\xfa\xcf",
    b"\xcf\xfa\xed\xfe",
    b"\xca\xfe\xba\xbe",
    b"\xbe\xba\xfe\xca",
    b"\xca\xfe\xba\xbf",
    b"\xbf\xba\xfe\xca",
}
for dirpath, _dirs, files in os.walk(root):
    for name in files:
        path = os.path.join(dirpath, name)
        try:
            with open(path, "rb") as fh:
                magic = fh.read(4)
        except OSError:
            continue
        if magic in magics:
            print(path)
PY
)

if [[ "$signed" -eq 0 ]]; then
  echo "no Mach-O files found in $qemu_dir" >&2
  exit 1
fi
echo "signed $signed Mach-O files in $qemu_dir"
