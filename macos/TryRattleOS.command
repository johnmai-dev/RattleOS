#!/bin/bash
# Double-clickable Terminal launcher. Looks for the app bundle beside it,
# then falls back to kernel images in the same folder.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
if [[ -x "$here/TryRattleOS.app/Contents/MacOS/TryRattleOS" ]]; then
  exec "$here/TryRattleOS.app/Contents/MacOS/TryRattleOS"
fi
exec "$here/TryRattleOS"
