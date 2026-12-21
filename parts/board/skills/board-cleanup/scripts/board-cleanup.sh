#!/usr/bin/env bash
# The board's cleanup pass, from the workspace root: board-cleanup.sh <item-id>. Writes the item's evidence, prints the summary.
set -uo pipefail
item=${1:?usage: board-cleanup.sh <item-id>}
b() { qboard "$@" 2>&1; }

folder=$(b show "$item" | sed -n 's/^folder: //p')
[ -n "$folder" ] || { b show "$item"; exit 1; }
ev=$folder/evidence; mkdir -p "$ev"

measure() {
  local code
  b check > "$1"; code=$?
  { echo "exit $code"; echo "board artifacts: $(du -sm .workspace/board/artifacts | cut -f1) MB"; } >> "$1"
  return $code
}
val() { sed -n "s/^$1: //p" "$2"; }

measure "$ev/board-before.txt" || { echo "qboard check fails before the run; fix it first: $ev/board-before.txt"; exit 1; }

b prune > "$ev/prune.txt"
n=$(sed -nE 's/^would delete: ([0-9]+) entries.*/\1/p' "$ev/prune.txt"); n=${n:-0}

s=()
b prs > "$ev/prs.txt"
b ls --stale 7 | grep -v '^(' > "$ev/stale.txt"
s+=("board statuses: $(grep -c 'every PR merged' "$ev/prs.txt") landed by prs, $(grep -c 'needs a ruling' "$ev/prs.txt") closed unmerged, $(grep -c . "$ev/stale.txt") stale 7 days or more; work the list in stale.txt")
if [ "$n" != 0 ]; then b prune --yes > "$ev/prune-yes.txt"; s+=("board prune: $(grep "^deleted:" "$ev/prune-yes.txt")")
else s+=("board prune: nothing to delete"); fi
b compact > "$ev/compact.txt"; s+=("board compact: $(tail -1 "$ev/compact.txt")")

measure "$ev/board-after.txt"; after=$?
b ls --all --json > "$ev/items.json"
s+=("board artifacts: $(val 'board artifacts' "$ev/board-before.txt") -> $(val 'board artifacts' "$ev/board-after.txt")")
idle=$(sed -n 's/^idle topic //p' "$ev/prune.txt" | paste -sd, - | sed 's/,/, /g')
[ -n "$idle" ] && s+=("idle topics, each on the user's word: $idle")

printf '%s\n' "${s[@]}" | tee "$ev/board-summary.txt"
[ "$after" = 0 ] || { echo "qboard check fails after the run; a done item lost its only proof: $ev/board-after.txt"; exit 1; }
