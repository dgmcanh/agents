#!/usr/bin/env bash
# Self-check for resolved_wt. Builds a throwaway repo with a conflicting merge and asserts each state.
set -uo pipefail
. "$(cd "$(dirname "$0")/.." && pwd)/lib.sh"

t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
r="$t/repo"; git init -q -b main "$r"; cd "$r"
git config user.email t@t; git config user.name t
echo a > f; git add f; git commit -qm a; a=$(git rev-parse HEAD)
echo b > f; git commit -qam b; b=$(git rev-parse HEAD)
git checkout -q -b pr "$a"; echo c > f; git commit -qam c; c=$(git rev-parse HEAD)
wt="$t/wt"; git worktree add -q --detach "$wt" "$c"
fail=0
check() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got '$2' want '$3'"; fail=1; }; }

git -C "$wt" merge -q --no-edit "$b" >/dev/null 2>&1
check "mid-merge"              "$(resolved_wt "$wt" "$c")" pending
echo resolved > "$wt/f"; git -C "$wt" add f
check "resolved, not committed" "$(resolved_wt "$wt" "$c")" pending
git -C "$wt" commit -q --no-edit; m=$(git -C "$wt" rev-parse HEAD)
check "committed, not pushed"  "$(resolved_wt "$wt" "$c")" pending
check "committed and pushed"   "$(resolved_wt "$wt" "$m")" resolved
echo x > "$wt/g"
check "pushed but dirty"       "$(resolved_wt "$wt" "$m")" pending

[ $fail = 0 ] && echo "PASS" || { echo "FAILED"; exit 1; }
