#!/usr/bin/env bash
# One workspace-cleanup pass, from the workspace root: cleanup.sh <item-id> [--yes]. Exit 3: prune entries await a yes.
# Bash, not Python under uv run: uv run holds uv's cache lock, so a uv cache prune inside it waits forever.
set -uo pipefail
A=$(cd "$(dirname "$0")/../../.." && pwd)
item=${1:?usage: cleanup.sh <item-id> [--yes]}; yes=${2:-}
b() { uv run "$A/skills/board/scripts/board.py" "$@" 2>&1; }

folder=$(b show "$item" | sed -n 's/^folder: //p')
[ -n "$folder" ] || { b show "$item"; exit 1; }
ev=$folder/evidence; mkdir -p "$ev"

measure() {
  local code
  b check > "$1"; code=$?
  { echo "exit $code"; echo "board artifacts: $(du -sm .workspace/board/artifacts | cut -f1) MB"
    echo "disk free: $(df -g . | awk 'NR==2{print $4}') GB"; } >> "$1"
  return $code
}
val() { sed -n "s/^$1: //p" "$2"; }

measure "$ev/before.txt" || { echo "board.py check fails before the run; fix it first: $ev/before.txt"; exit 1; }

b prune > "$ev/prune.txt"
n=$(sed -nE 's/^would move: ([0-9]+) entries.*/\1/p' "$ev/prune.txt"); n=${n:-0}
if [ "$n" != 0 ] && [ "$yes" != --yes ]; then
  echo "ASK: board prune would move $(grep '^would move:' "$ev/prune.txt" | cut -d' ' -f3-) to the Trash; listing in $ev/prune.txt."
  echo "Nothing changed; re-run with --yes after the user's yes."
  exit 3
fi

s=()
b prs > "$ev/prs.txt"
b ls --stale 7 | grep -v '^(' > "$ev/stale.txt"
s+=("board statuses: $(grep -c 'every PR merged' "$ev/prs.txt") landed by prs, $(grep -c 'needs a ruling' "$ev/prs.txt") closed unmerged, $(grep -c . "$ev/stale.txt") stale 7 days or more; work the list in stale.txt")
if [ "$n" != 0 ]; then b prune --yes > "$ev/prune-yes.txt"; s+=("board prune: $(grep "^moved:" "$ev/prune-yes.txt")")
else s+=("board prune: nothing to move"); fi
b compact > "$ev/compact.txt"; s+=("board compact: $(tail -1 "$ev/compact.txt")")

uv run "$A/scripts/repos-sync/repos_sync.py" prune --yes > "$ev/worktrees-prune.txt" 2>&1
c() { grep -c "^$1" "$ev/worktrees-prune.txt"; }
wfail=$(c FAIL)
s+=("merged worktrees: $(c removed) removed, $(c keep) kept, $wfail failed")

uv run "$A/skills/tauri-builds/scripts/stale-targets.py" . > "$ev/stale-targets.txt" 2>&1
s+=("rust targets: $(grep -c "$(printf '\t')" "$ev/stale-targets.txt") found, see the tauri-builds Cleanup section")

timeout 600 uv cache prune > "$ev/uv-cache-prune.txt" 2>&1
s+=("uv cache: $(tail -1 "$ev/uv-cache-prune.txt")")

raw=$HOME/Library/Containers/com.docker.docker/Data/vms/0/data/Docker.raw
[ -f "$raw" ] && raw=", Docker.raw $(ls -ls "$raw" | awk '{printf "%.1f", $1*512/1073741824}') GB on disk" || raw=
if timeout 20 docker info > /dev/null 2>&1; then s+=("docker: running$raw; the docker-cleanup skill owns the delete")
else s+=("docker: not running$raw; skipped, the docker-cleanup skill needs it up"); fi

measure "$ev/after.txt"; after=$?
s+=("board artifacts: $(val 'board artifacts' "$ev/before.txt") -> $(val 'board artifacts' "$ev/after.txt"); disk free: $(val 'disk free' "$ev/before.txt") -> $(val 'disk free' "$ev/after.txt")")
idle=$(sed -n 's/^idle topic //p' "$ev/prune.txt" | paste -sd, - | sed 's/,/, /g')
[ -n "$idle" ] && s+=("idle topics, each on the user's word: $idle")

printf '%s\n' "${s[@]}" | tee "$ev/summary.txt"
[ "$after" = 0 ] || { echo "board.py check fails after the run; put the lost proof back from the Trash: $ev/after.txt"; exit 1; }
[ "$wfail" = 0 ] || { echo "a worktree remove failed; item left in progress"; exit 1; }
b mv "$item" done --note "$(printf '%s; ' "${s[@]}" | sed 's/; $//')" | tail -1
