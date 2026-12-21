#!/usr/bin/env bash
# One workspace-cleanup pass, from the workspace root: cleanup.sh <evidence-dir> [items.json]. Prints the summary.
# Bash, not Python under uv run: uv run holds uv's cache lock, so a uv cache prune inside it waits forever.
set -uo pipefail
A=$(cd -P "$(dirname "$0")/../../../.." && pwd)
ev=${1:?usage: cleanup.sh <evidence-dir> [items.json]}
items=${2:+--statuses $2}
mkdir -p "$ev"

free() { df -g . | awk 'NR==2{print $4}'; }
before=$(free)
s=()

uv run "$A/repos-sync/scripts/repos-sync/repos_sync.py" prune --yes > "$ev/worktrees-prune.txt" 2>&1
c() { grep -c "^$1" "$ev/worktrees-prune.txt"; }
wfail=$(c FAIL)
s+=("merged worktrees: $(c removed) removed, $(c keep) kept, $wfail failed")

uv run "$A/rust/skills/rust-builds/scripts/stale-targets.py" . $items > "$ev/stale-targets.txt" 2>&1
s+=("rust targets: $(grep -c "$(printf '\t')" "$ev/stale-targets.txt") found, see the rust-builds Cleanup section")

timeout 600 uv cache prune > "$ev/uv-cache-prune.txt" 2>&1
s+=("uv cache: $(tail -1 "$ev/uv-cache-prune.txt")")

raw=$HOME/Library/Containers/com.docker.docker/Data/vms/0/data/Docker.raw
[ -f "$raw" ] && raw=", Docker.raw $(ls -ls "$raw" | awk '{printf "%.1f", $1*512/1073741824}') GB on disk" || raw=
if timeout 20 docker info > /dev/null 2>&1; then s+=("docker: running$raw; the docker-cleanup skill owns the delete")
else s+=("docker: not running$raw; skipped, the docker-cleanup skill needs it up"); fi

s+=("disk free: $before -> $(free) GB")
printf '%s\n' "${s[@]}" | tee "$ev/summary.txt"
[ "$wfail" = 0 ] || { echo "a worktree remove failed"; exit 1; }
