#!/bin/bash
# Build a TryRattleOS Mac zip from a kernel32.elf and initramfs.tar.
# Usage: macos/pack.sh kernel32.elf initramfs.tar [output.zip] [server|desktop]
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
kernel="${1:-}"
initrd="${2:-}"
out="${3:-$root/build/TryRattleOS-mac.zip}"
mode="${4:-server}"
if [[ -z "$kernel" || -z "$initrd" ]]; then
  echo "usage: macos/pack.sh kernel32.elf initramfs.tar [output.zip] [server|desktop]" >&2
  exit 2
fi
if [[ "$mode" != server && "$mode" != desktop ]]; then
  echo "mode must be server or desktop" >&2
  exit 2
fi
if [[ "$mode" == desktop ]]; then
  folder="TryRattleOS-desktop"
  app_name="TryRattleOS Desktop"
  bundle_id="dev.johnmai.TryRattleOS.Desktop"
else
  folder="TryRattleOS-server"
  app_name="TryRattleOS Server"
  bundle_id="dev.johnmai.TryRattleOS.Server"
fi
bottles="${QEMU_MAC_BOTTLES:-$root/macos/.qemu-bottles}"
runtime="$(mktemp -d)"
stage="$(mktemp -d)"
trap 'rm -rf "$stage" "$runtime"' EXIT
python3 "$root/macos/fetch-qemu-bottles.py" "$bottles"
python3 "$root/macos/bundle-qemu.py" "$bottles" "$runtime/qemu"
app="$stage/$folder/$app_name.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp "$root/macos/TryRattleOS.app/Contents/Info.plist" "$app/Contents/Info.plist"
python3 - "$app/Contents/Info.plist" "$app_name" "$bundle_id" <<'PY'
import pathlib, sys
path, name, bundle = sys.argv[1:]
text = pathlib.Path(path).read_text()
text = text.replace(
    "<key>CFBundleDisplayName</key>\n  <string>TryRattleOS</string>",
    f"<key>CFBundleDisplayName</key>\n  <string>{name}</string>",
)
text = text.replace(
    "<key>CFBundleName</key>\n  <string>TryRattleOS</string>",
    f"<key>CFBundleName</key>\n  <string>{name}</string>",
)
text = text.replace("dev.johnmai.TryRattleOS", bundle)
pathlib.Path(path).write_text(text)
PY
cp "$root/macos/TryRattleOS.app/Contents/MacOS/TryRattleOS" "$app/Contents/MacOS/TryRattleOS"
cp "$root/macos/TryRattleOS.icns" "$app/Contents/Resources/TryRattleOS.icns"
printf '%s\n' "$mode" > "$app/Contents/Resources/mode"
cp "$root/macos/TryRattleOS.command" "$stage/$folder/TryRattleOS.command"
cp "$root/macos/TRY.txt" "$stage/$folder/TRY.txt"
cp "$kernel" "$app/Contents/Resources/kernel32.elf"
cp "$initrd" "$app/Contents/Resources/initramfs.tar"
cp -R "$runtime/qemu" "$app/Contents/Resources/qemu"
chmod +x "$app/Contents/MacOS/TryRattleOS" "$stage/$folder/TryRattleOS.command"
chmod +x "$app/Contents/Resources/qemu/bin/qemu-system-x86_64"
bash "$root/macos/sign-qemu.sh" "$app/Contents/Resources/qemu"
mkdir -p "$(dirname "$out")"
rm -f "$out"
(cd "$stage" && zip -qry "$out" "$folder")
(cd "$(dirname "$out")" && sha256sum "$(basename "$out")" > "$(basename "$out").sha256")
echo "wrote $out"
