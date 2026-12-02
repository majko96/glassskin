#!/bin/bash
# Deploy GlassSkin to a piCorePlayer over SSH.
#
#   scripts/deploy.sh <pcp-host> [ssh-user]       e.g. scripts/deploy.sh 192.168.1.50
#
# - copies the applet to /home/tc/.jivelite/userpath/applets/GlassSkin
# - saves it permanently with `filetool.sh -b` (piCorePlayer runs from RAM, without the
#   backup the skin disappears after reboot)
# - restarts jivelite
# Then on the touchscreen: Settings -> Screen -> Skin -> "Glass (800x480)".
set -euo pipefail

HOST="${1:?usage: $0 <pcp-host> [ssh-user]}"
USER_NAME="${2:-tc}"
TARGET="$USER_NAME@$HOST"
REMOTE_DIR="/home/tc/.jivelite/userpath/applets"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "==> Kopírujem skin na $TARGET"
ssh "$TARGET" "mkdir -p '$REMOTE_DIR' && rm -rf '$REMOTE_DIR/GlassSkin'"
# tar over ssh: works with the busybox tools available on piCorePlayer (no rsync needed)
tar -C "$ROOT" -czf - --exclude '.DS_Store' GlassSkin | ssh "$TARGET" "tar -C '$REMOTE_DIR' -xzf -"

echo "==> Ukladám zmeny natrvalo (filetool.sh -b)"
ssh "$TARGET" "filetool.sh -b" >/dev/null

echo "==> Reštartujem Jivelite"
# piCorePlayer's jivelite.sh relaunches jivelite when the process exits
if ssh "$TARGET" "sudo pkill -x jivelite"; then
    echo "    jivelite reštartovaný"
else
    echo "    jivelite nebežal alebo sa nepodarilo reštartovať - reštartuj ho z pCP web UI (Tweaks -> Jivelite) alebo reboot"
fi

echo "Hotovo. Na displeji: Nastavenia -> Obrazovka -> Vzhľad -> \"Glass (800x480)\""
