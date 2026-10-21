#!/usr/bin/env bash
# Self-check for ignore_noise. Builds a throwaway repo with a nested worktree and a node_modules symlink.
set -uo pipefail
. "$(cd "$(dirname "$0")/.." && pwd)/lib.sh"

t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
r="$t/repo"; git init -q "$r"; cd "$r"
git config user.email t@t; git config user.name t
mkdir pw; echo a > pw/f; git add pw/f; git commit -qm a
git worktree add -q .worktrees/wt -b wt
mkdir pw/node_modules; ln -s ../../../pw/node_modules .worktrees/wt/pw/node_modules
fail=0
check() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got '$2' want '$3'"; fail=1; }; }

check "main reads dirty before"     "$(git status --porcelain)" "?? .worktrees/"
check "worktree reads dirty before" "$(git -C .worktrees/wt status --porcelain)" "?? pw/node_modules"
ignore_noise "$r"
check "main clean after"            "$(git status --porcelain)" ""
check "worktree clean after"        "$(git -C .worktrees/wt status --porcelain)" ""
ignore_noise "$r"
check "second run adds no lines"    "$(wc -l < .git/info/exclude | tr -d ' ')" "$(grep -c . .git/info/exclude)"
check "  ... and no duplicates"     "$(grep -v '^#' .git/info/exclude | sort | uniq -d)" ""

[ $fail = 0 ] && echo "PASS" || { echo "FAILED"; exit 1; }
