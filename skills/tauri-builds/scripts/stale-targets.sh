#!/bin/sh
# List each cargo target/ under source/, .workspace/.wt and .workspace/board: size, path, and the board item above it.
# Read-only: it never deletes. Usage: stale-targets.sh [workspace-root]
set -eu

here=$(cd "$(dirname "$0")" && pwd)
root=${1:-${CLAUDE_PROJECT_DIR:-}}
if [ -z "$root" ]; then
  root=$PWD
  while [ "$root" != / ] && [ ! -d "$root/.workspace" ]; do root=$(dirname "$root"); done
fi
cd "$root"
dirs=""
for d in source .workspace/.wt .workspace/board; do [ -d "$d" ] && dirs="$dirs $d"; done
[ -n "$dirs" ] || { echo "no source, .workspace/.wt or .workspace/board under $root" >&2; exit 0; }

# shellcheck disable=SC2086
find $dirs \( -name node_modules -o -name .git \) -prune -o -type d -name target -prune -print 2>/dev/null |
while IFS= read -r t; do
  # cargo owns it: its tag, or its rustc cache where a folder made before cargo got no tag
  [ -f "$t/CACHEDIR.TAG" ] || [ -f "$t/.rustc_info.json" ] || continue
  size=$(du -sh "$t" 2>/dev/null | cut -f1)
  item="-"
  case "$t" in
    source/*) item="(checkout)" ;;
    .workspace/board/artifacts/*)
      item="(no item)"
      # an item folder is artifacts/<topic>/<block>/<id>, or artifacts/<topic>/<id> for a ticket
      for f in 6 5; do
        id=$(printf '%s\n' "$t" | cut -d/ -f"$f")
        status=$(uv run "$here/../../board/scripts/board.py" --root .workspace/board show "$id" 2>/dev/null | sed -n 's/^status: //p' | head -n 1)
        if [ -n "$status" ]; then item="$(printf '%s\n' "$t" | cut -d/ -f1-"$f") ($status)"; break; fi
      done ;;
  esac
  printf '%s\t%s\t%s\n' "$size" "$t" "$item"
done | sort -h
