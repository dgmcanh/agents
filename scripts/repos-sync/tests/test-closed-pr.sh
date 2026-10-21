#!/usr/bin/env bash
# Self-check for closed_pr. Builds a throwaway repo and asserts each closed-unmerged state.
set -uo pipefail
. "$(cd "$(dirname "$0")/.." && pwd)/lib.sh"

t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
r="$t/repo"; git init -q -b main "$r"; cd "$r"
git config user.email t@t; git config user.name t
echo a > f; git add f; git commit -qm a
git checkout -q -b fix; echo b > f; git commit -qam b; b=$(git rev-parse HEAD)
echo c > f; git commit -qam c; c=$(git rev-parse HEAD)
git checkout -q main
fail=0
check() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got '$2' want '$3'"; fail=1; }; }

check "no closed PR"             "$(closed_pr "$r" fix "other $c 1")"  ""
check "tip is the PR head"       "$(closed_pr "$r" fix "fix $c 7")"    "closed-unmerged #7"
git branch -q -f fix "$b"
check "tip behind the PR head"   "$(closed_pr "$r" fix "fix $c 7")"    "closed-unmerged #7"
git branch -q -f fix "$c"
check "local commits after it"   "$(closed_pr "$r" fix "fix $b 7")"    "closed-unmerged #7, local commits after it"
check "older PR, newer PR holds" "$(closed_pr "$r" fix "fix $b 6
fix $c 7")" "closed-unmerged #7"
check "unknown branch"           "$(closed_pr "$r" nope "nope $c 7")"  ""

[ $fail = 0 ] && echo "PASS" || { echo "FAILED"; exit 1; }
