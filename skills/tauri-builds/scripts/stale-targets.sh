#!/bin/sh
# List each cargo target/ under .workspace/.wt and .workspace/board: size, path, and the board item above it.
# Read-only: it never deletes. Usage: stale-targets.sh [workspace-root]
set -eu

root=${1:-${CLAUDE_PROJECT_DIR:-}}
if [ -z "$root" ]; then
  root=$PWD
  while [ "$root" != / ] && [ ! -d "$root/.workspace" ]; do root=$(dirname "$root"); done
fi
cd "$root"
dirs=""
for d in .workspace/.wt .workspace/board; do [ -d "$d" ] && dirs="$dirs $d"; done
[ -n "$dirs" ] || { echo "no .workspace/.wt or .workspace/board under $root" >&2; exit 0; }

# shellcheck disable=SC2086
find $dirs -name node_modules -prune -o -name CACHEDIR.TAG -path '*/target/*' -print 2>/dev/null |
while IFS= read -r tag; do
  t=$(dirname "$tag")
  size=$(du -sh "$t" 2>/dev/null | cut -f1)
  item="-"
  p=$(dirname "$t")
  while [ "$p" != "." ] && [ "$p" != ".workspace" ]; do
    if [ -f "$p/item.md" ]; then
      status=$(sed -n 's/^status: *//p' "$p/item.md" | head -n 1)
      item="$p (${status:-no status})"
      break
    fi
    p=$(dirname "$p")
  done
  printf '%s\t%s\t%s\n' "$size" "$t" "$item"
done | sort -h
