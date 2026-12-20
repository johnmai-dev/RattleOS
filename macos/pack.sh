#!/bin/bash
# Build TryRattleOS-mac.zip from a kernel32.elf and initramfs.tar.
# Usage: macos/pack.sh kernel32.elf initramfs.tar [output.zip]
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
kernel="${1:-}"
initrd="${2:-}"
out="${3:-$root/build/TryRattleOS-mac.zip}"
if [[ -z "$kernel" || -z "$initrd" ]]; then
  echo "usage: macos/pack.sh kernel32.elf initramfs.tar [output.zip]" >&2
  exit 2
fi
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
app="$stage/TryRattleOS/TryRattleOS.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp "$root/macos/TryRattleOS.app/Contents/Info.plist" "$app/Contents/Info.plist"
cp "$root/macos/TryRattleOS.app/Contents/MacOS/TryRattleOS" "$app/Contents/MacOS/TryRattleOS"
cp "$root/macos/TryRattleOS.command" "$stage/TryRattleOS/TryRattleOS.command"
cp "$root/macos/TRY.txt" "$stage/TryRattleOS/TRY.txt"
cp "$kernel" "$app/Contents/Resources/kernel32.elf"
cp "$initrd" "$app/Contents/Resources/initramfs.tar"
chmod +x "$app/Contents/MacOS/TryRattleOS" "$stage/TryRattleOS/TryRattleOS.command"
mkdir -p "$(dirname "$out")"
rm -f "$out"
(cd "$stage" && zip -qry "$out" TryRattleOS)
(cd "$(dirname "$out")" && sha256sum "$(basename "$out")" > "$(basename "$out").sha256")
echo "wrote $out"
