#!/bin/bash
# Build RattleOS user programs: Rattle (user/<prog>/src/main.rt) +
# rattleos-rt (user/rt, core+alloc, no std) + one asm stub
# (user/stub/user.S). Output build/user/<prog>.elf, linked at the
# user window base 0x1_0000_0000 for the kernel ELF loader.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)
RATTLE_BIN=${RATTLE_BIN:-$ROOT/../toolchain/extracted/rattle-3237c1496-x86_64-linux/rattle}
BUILD=$ROOT/build
mkdir -p "$BUILD/user"
LIBCRATES="core os access heap global alloc"

# rattleos-rt library crate (depends on core + alloc)
ifaces=""; exports=""; objects=""
for d in $LIBCRATES; do
  ifaces="$ifaces --interface $BUILD/lib/$d.rti --codegen-interface $BUILD/lib/$d.rtc"
  exports="$exports $BUILD/lib/$d.rtg"
  objects="$objects $BUILD/lib/$d.rts"
done
echo "== rattleos-rt"
"$RATTLE_BIN" interface --crate-name rt \
  --output "$BUILD/user/rt.rti" --codegen-output "$BUILD/user/rt.rtc" \
  --interface "$BUILD/lib/core.rti" --codegen-interface "$BUILD/lib/core.rtc" \
  --interface "$BUILD/lib/alloc.rti" --codegen-interface "$BUILD/lib/alloc.rtc" \
  user/rt/src/lib.rt
"$RATTLE_BIN" bodies --crate-name rt \
  --output "$BUILD/user/rt.rtb" --export-output "$BUILD/user/rt.rtg" \
  --interface "$BUILD/lib/core.rti" --codegen-interface "$BUILD/lib/core.rtc" \
  --interface "$BUILD/lib/alloc.rti" --codegen-interface "$BUILD/lib/alloc.rtc" \
  user/rt/src/lib.rt
"$RATTLE_BIN" object --crate-name rt \
  --output "$BUILD/user/rt.rts" "$BUILD/user/rt.rtb" \
  "$BUILD/lib/core.rtg" "$BUILD/lib/alloc.rtg"

for prog in "$@"; do
  echo "== user program: $prog"
  "$RATTLE_BIN" bodies --crate-name "$prog" \
    --output "$BUILD/user/$prog.rtb" --export-output "$BUILD/user/$prog.rtg" \
    $ifaces \
    --interface "$BUILD/user/rt.rti" --codegen-interface "$BUILD/user/rt.rtc" \
    "user/$prog/src/main.rt"
  o3=""
  if [ "$prog" = bob ]; then
    o3="-O3"
  fi
  "$RATTLE_BIN" object --crate-name "$prog" \
    --output "$BUILD/user/$prog.rts" $o3 "$BUILD/user/$prog.rtb" \
    $exports "$BUILD/user/rt.rtg"
  "$RATTLE_BIN" imports --crate-name "$prog" \
    --output "$BUILD/user/$prog-imports.o" \
    "$BUILD/user/$prog.rts" $objects "$BUILD/user/rt.rts"
  echo "-- $prog foreign symbols:"
  nm "$BUILD/user/$prog-imports.o" | grep ' U ' || true
  as -o "$BUILD/user/user-stub.o" user/stub/user.S
  ld -T user/stub/user.ld -nostdlib -o "$BUILD/user/$prog-image.elf" \
    "$BUILD/user/user-stub.o" "$BUILD/user/$prog-imports.o"
  if nm "$BUILD/user/$prog-image.elf" | grep -q ' U '; then
    echo "undefined symbols in $prog image:" >&2
    nm "$BUILD/user/$prog-image.elf" | grep ' U ' >&2
    exit 1
  fi
  "$RATTLE_BIN" link --unproved --crate-name "$prog" \
    --output "$BUILD/user/$prog.elf" --image "$BUILD/user/$prog-image.elf" \
    --table-space 1048576 --stack-size 2097152 \
    "$BUILD/user/$prog.rts" $objects "$BUILD/user/rt.rts"
  python3 tools/patch-thread-exit.py "$BUILD/user/$prog.elf"
  ls -l "$BUILD/user/$prog.elf"
done
