#!/usr/bin/env bash
# Self-check for ff_branch. Builds a throwaway repo and asserts each outcome.
set -uo pipefail
. "$(cd "$(dirname "$0")/.." && pwd)/lib.sh"

t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
r="$t/repo"; git init -q "$r"; cd "$r"
git config user.email t@t; git config user.name t
echo a > f; git add f; git commit -qm a; a=$(git rev-parse HEAD)
echo b > f; git commit -qam b; b=$(git rev-parse HEAD)
fail=0
check() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got '$2' want '$3'"; fail=1; }; }

git branch plain "$a"
check "plain branch moves"      "$(ff_branch "$r" plain "$b")" ok
check "  ... ref now at target" "$(git -C "$r" rev-parse plain)" "$b"

check "already there"           "$(ff_branch "$r" plain "$b")" uptodate
check "absent branch"           "$(ff_branch "$r" nope "$b")"  fail

git branch behind "$a"; git worktree add -q "$t/wt" behind
check "clean worktree moves"    "$(ff_branch "$r" behind "$b")" ok-worktree
check "  ... ref now at target" "$(git -C "$r" rev-parse behind)" "$b"

git branch back "$a"; git -C "$t/wt" checkout -q back; echo dirt > "$t/wt/f"
check "dirty worktree refused"  "$(ff_branch "$r" back "$b")" dirty
check "  ... ref left alone"    "$(git -C "$r" rev-parse back)" "$a"

git -C "$t/wt" checkout -qf behind
git branch side "$a"; git checkout -q side; echo c > f; git commit -qam c; git checkout -q master 2>/dev/null || git checkout -q main
git branch ahead "$b"
check "ahead left alone"        "$(ff_branch "$r" ahead "$a")" ahead
check "  ... ref left alone"    "$(git -C "$r" rev-parse ahead)" "$b"

check "diverged refused"        "$(ff_branch "$r" side "$b")" diverged

[ $fail = 0 ] && echo "PASS" || { echo "FAILED"; exit 1; }
