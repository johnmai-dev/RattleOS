#!/bin/bash
# Double-clickable Terminal launcher. Looks for the app bundle beside it,
# then falls back to kernel images in the same folder.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
for app in "$here"/*.app; do
  if [[ -x "$app/Contents/MacOS/TryRattleOS" ]]; then
    exec "$app/Contents/MacOS/TryRattleOS"
  fi
done
exec "$here/TryRattleOS"
