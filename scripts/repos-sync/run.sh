#!/usr/bin/env bash
# Sync every source/ checkout, update the pull requests, remove what merged PRs left behind, land their board items.
# Args are passed to update.sh: zero = every open PR you opened, or a list of PR URLs.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
echo "== sync =="
"$here/sync.sh"
echo "== pull requests =="
"$here/update.sh" "$@"
echo "== cleanup =="
"$here/prune.sh" --yes
if [ -d .workspace/board ]; then
  echo "== board =="
  uv run "$here/../../skills/board/scripts/board.py" prs
fi
