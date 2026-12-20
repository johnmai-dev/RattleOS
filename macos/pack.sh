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
bottles="${QEMU_MAC_BOTTLES:-$root/macos/.qemu-bottles}"
runtime="$(mktemp -d)"
stage="$(mktemp -d)"
trap 'rm -rf "$stage" "$runtime"' EXIT
python3 "$root/macos/fetch-qemu-bottles.py" "$bottles"
python3 "$root/macos/bundle-qemu.py" "$bottles" "$runtime/qemu"
app="$stage/TryRattleOS/TryRattleOS.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp "$root/macos/TryRattleOS.app/Contents/Info.plist" "$app/Contents/Info.plist"
cp "$root/macos/TryRattleOS.app/Contents/MacOS/TryRattleOS" "$app/Contents/MacOS/TryRattleOS"
cp "$root/macos/TryRattleOS.icns" "$app/Contents/Resources/TryRattleOS.icns"
cp "$root/macos/TryRattleOS.command" "$stage/TryRattleOS/TryRattleOS.command"
cp "$root/macos/TRY.txt" "$stage/TryRattleOS/TRY.txt"
cp "$kernel" "$app/Contents/Resources/kernel32.elf"
cp "$initrd" "$app/Contents/Resources/initramfs.tar"
cp -R "$runtime/qemu" "$app/Contents/Resources/qemu"
chmod +x "$app/Contents/MacOS/TryRattleOS" "$stage/TryRattleOS/TryRattleOS.command"
chmod +x "$app/Contents/Resources/qemu/bin/qemu-system-x86_64"
bash "$root/macos/sign-qemu.sh" "$app/Contents/Resources/qemu"
mkdir -p "$(dirname "$out")"
rm -f "$out"
(cd "$stage" && zip -qry "$out" TryRattleOS)
(cd "$(dirname "$out")" && sha256sum "$(basename "$out")" > "$(basename "$out").sha256")
echo "wrote $out"
