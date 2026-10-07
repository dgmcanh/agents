#!/bin/bash
# Usage: IDS="<ids>" [ALLOW_TEST_LOSS=1] [RESTART_MATCH=<regex>] land.sh <dev tree> <served tree> <board> <message> <path>...
# Commits only the named paths in the dev tree, cherry-picks onto the served tree, marks the ids landed on the board, resets a clean dev tree.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
DEV=$1; SERVED=$2; BOARD=$3; MSG=$4; shift 4
cd "$DEV"
git add -N -- "$@"
if [ -z "${ALLOW_TEST_LOSS:-}" ]; then
  LOSS=$(git diff --numstat HEAD -- "$@" | awk '$3 ~ /(\.test\.|\.spec\.|__tests__\/|\/tests?\/)/ && $2 > $1 { print $3 " -" $2 " +" $1 }')
  if [ -n "$LOSS" ]; then echo "REFUSED: a test file loses lines: $LOSS (ALLOW_TEST_LOSS=1 lands it anyway)"; exit 1; fi
fi
git commit -q -o -F - -- "$@" <<EOF
$MSG
EOF
SHA=$(git rev-parse HEAD)
[ -z "$(git status --short)" ] || echo "LEFT IN $DEV: $(git status --short | tr '\n' ' ')"
cd "$SERVED"
if ! git cherry-pick "$SHA" >/dev/null 2>&1; then
  echo "CONFLICT on: $(git diff --name-only --diff-filter=U | tr '\n' ' ')"
  git cherry-pick --abort
  echo "aborted; served tree back at $(git rev-parse --short HEAD); $SHA stays on the dev branch"
  exit 1
fi
NEW=$(git rev-parse --short HEAD)
echo "landed $SHA as $NEW: $(git log -1 --format=%s)"
git show --stat --format= HEAD
[ -z "${IDS:-}" ] || python3 "$HERE/../../board/scripts/board.py" --root "$BOARD" land "$NEW" $IDS || echo "board.py failed; run it by hand: board.py land $NEW $IDS"
if [ -n "${RESTART_MATCH:-}" ] && git show --name-only --format= HEAD | grep -q "$RESTART_MATCH"; then echo "RESTART NEEDED: this land touches $RESTART_MATCH"; fi
cd "$DEV"
if [ -z "$(git status --short)" ]; then git reset -q --hard "$NEW"; echo "dev branch reset to $NEW"; else echo "dev tree not clean: no reset"; fi
