#!/bin/bash
# Build RattleOS. Authored code: Rattle (kernel/src + user/) + asm
# machine-boundary stubs (stub/stub.S, user/stub/user.S). Toolchain:
# the Rattle compiler and its library crates (core/os/access/heap/
# global/alloc -- no std), GNU as/ld for the stubs. No C, no
# third-party code.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)
RATTLE_BIN=${RATTLE_BIN:-$ROOT/../toolchain/extracted/rattle-3237c1496-x86_64-linux/rattle}
RATTLE_SRC=${RATTLE_SRC:-$ROOT/../research/rattle-src}
LIBSRC=$RATTLE_SRC/rattle/library
BUILD=$ROOT/build
mkdir -p "$BUILD/lib" "$BUILD/user"
LIBCRATES="core os access heap global alloc"
declare -A DEPS=( [core]="" [os]="core" [access]="core os" \
  [heap]="core access os" [global]="core" [alloc]="core global" )
USER_PROGRAMS="shell hello threads bench crash execer agent mcpserve bobmcp calc netping nethttp ping curl sh bob desktop edit calculator view monitor settings clock chromif"

if [ ! -x "$RATTLE_BIN" ]; then
  echo "rattle compiler not found at $RATTLE_BIN (see README.md)" >&2
  exit 1
fi
echo "library crates (kernel+user, no std): $LIBCRATES"

# 1. Rattle library crates (cached; they are part of Rattle).
for c in $LIBCRATES; do
  if [ -f "$BUILD/lib/$c.rts" ] && [ -z "${FORCE_LIB:-}" ]; then continue; fi
  echo "== rattle library crate: $c"
  ifaces=""; exports=""
  for d in ${DEPS[$c]}; do
    ifaces="$ifaces --interface $BUILD/lib/$d.rti --codegen-interface $BUILD/lib/$d.rtc"
    exports="$exports $BUILD/lib/$d.rtg"
  done
  "$RATTLE_BIN" interface --crate-name "$c" \
    --library-crates core,os,access,heap,global,alloc \
    --output "$BUILD/lib/$c.rti" --codegen-output "$BUILD/lib/$c.rtc" \
    $ifaces "$LIBSRC/$c/src/lib.rt"
  "$RATTLE_BIN" bodies --crate-name "$c" \
    --library-crates core,os,access,heap,global,alloc \
    --output "$BUILD/lib/$c.rtb" --export-output "$BUILD/lib/$c.rtg" \
    $ifaces "$LIBSRC/$c/src/lib.rt"
  "$RATTLE_BIN" object --crate-name "$c" \
    --library-crates core,os,access,heap,global,alloc \
    --output "$BUILD/lib/$c.rts" "$BUILD/lib/$c.rtb" $exports
done

# 2. User programs -> initramfs (ustar, unpacked into ramfs at boot)
RATTLE_BIN=$RATTLE_BIN ./tools/build-user.sh $USER_PROGRAMS
python3 tools/gen_cjk_font.py
python3 tools/mkinitramfs.py

# 3. Kernel crate (all Rattle, core+alloc)
echo "== rattle kernel crate: rattleos"
ifaces=""; exports=""; objects=""
for d in $LIBCRATES; do
  ifaces="$ifaces --interface $BUILD/lib/$d.rti --codegen-interface $BUILD/lib/$d.rtc"
  exports="$exports $BUILD/lib/$d.rtg"
  objects="$objects $BUILD/lib/$d.rts"
done
"$RATTLE_BIN" bodies --crate-name rattleos \
  --output "$BUILD/rattleos.rtb" --export-output "$BUILD/rattleos.rtg" \
  $ifaces kernel/src/main.rt
"$RATTLE_BIN" object --crate-name rattleos \
  --output "$BUILD/rattleos.rts" "$BUILD/rattleos.rtb" $exports
"$RATTLE_BIN" imports --crate-name rattleos \
  --output "$BUILD/imports.o" "$BUILD/rattleos.rts" $objects
echo "-- kernel foreign symbols the image must provide:"
nm "$BUILD/imports.o" | grep ' U ' || true

# 4. asm machine boundary + imports -> image ELF
echo "== asm stub image"
as -o "$BUILD/stub.o" stub/stub.S
ld -T stub/kernel.ld -nostdlib -o "$BUILD/image.elf" \
  "$BUILD/stub.o" "$BUILD/imports.o"
if nm "$BUILD/image.elf" | grep -q ' U '; then
  echo "undefined symbols in image:" >&2
  nm "$BUILD/image.elf" | grep ' U ' >&2
  exit 1
fi

# 5. Join the Rattle program into the image -> kernel ELF
echo "== rattle link (join)"
"$RATTLE_BIN" link --unproved --crate-name rattleos \
  --output "$BUILD/kernel.elf" --image "$BUILD/image.elf" \
  --table-space 4194304 --stack-size 8388608 \
  "$BUILD/rattleos.rts" $objects
ls -l "$BUILD/kernel.elf"
readelf -lW "$BUILD/kernel.elf" | grep -E 'LOAD|Entry'

python3 - "$BUILD/kernel.elf" <<'PY'
import struct, sys
data = open(sys.argv[1], 'rb').read()
magic = struct.pack('<I', 0x1BADB002)
off = data[:8192].find(magic)
assert off >= 0 and off % 4 == 0, 'multiboot header not in first 8 KiB'
e_phoff, = struct.unpack_from('<Q', data, 32)
e_phentsize, e_phnum = struct.unpack_from('<HH', data, 54)
end = 0
for i in range(e_phnum):
    p_type, _, _, p_vaddr, _, _, p_memsz, _ = struct.unpack_from(
        '<IIQQQQQQ', data, e_phoff + i * e_phentsize)
    if p_type == 1:
        end = max(end, p_vaddr + p_memsz)
print(f'multiboot header at file offset {off}, kernel image end {end:#x} '
      f'(stack base 0x1800000)')
assert end < 0x1800000, 'kernel image overlaps main stack!'
PY

echo "-- authored code census:"
echo -n "kernel Rattle: "; wc -l kernel/src/*.rt | tail -1
echo -n "user Rattle:   "; wc -l user/*/src/*.rt | tail -1
echo -n "asm stubs:     "; wc -l stub/stub.S user/stub/user.S | tail -1
find kernel user stub -name '*.c' -o -name '*.h' -o -name '*.rs' | grep . \
  && exit 1 || echo "no C/Rust sources"
grep -rn "use std::\|std::thread\|println!\|format!" kernel/src user --include='*.rt' \
  | grep -v ':[[:space:]]*//' \
  && { echo "std usage found" >&2; exit 1; } || echo "no std usage in kernel/user sources"
sha256sum "$BUILD/kernel.elf" "$BUILD/initramfs.tar" "$BUILD"/user/shell.elf "$BUILD"/user/hello.elf \
  "$BUILD"/user/threads.elf "$BUILD"/user/bench.elf "$BUILD"/user/crash.elf \
  "$BUILD"/user/execer.elf "$BUILD"/user/agent.elf "$BUILD"/user/mcpserve.elf "$BUILD"/user/calc.elf \
  "$BUILD"/user/netping.elf "$BUILD"/user/nethttp.elf \
  "$BUILD"/user/ping.elf "$BUILD"/user/curl.elf "$BUILD"/user/sh.elf
echo "build OK"
