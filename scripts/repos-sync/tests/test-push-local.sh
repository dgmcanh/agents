#!/usr/bin/env bash
# Self-check for push_local. Builds a throwaway repo plus a bare "remote" and asserts each outcome.
set -uo pipefail
. "$(cd "$(dirname "$0")/.." && pwd)/lib.sh"

t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
rem="$t/remote.git"; git init -q --bare "$rem"
r="$t/repo"; git init -q -b main "$r"; cd "$r"
git config user.email t@t; git config user.name t
echo a > f; git add f; git commit -qm a; a=$(git rev-parse HEAD)
git push -q "$rem" main
echo b > f; git commit -qam b; b=$(git rev-parse HEAD)
fail=0
check() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got '$2' want '$3'"; fail=1; }; }

check "ahead of remote pushes"  "$(push_local "$r" main "$rem" "$a")" pushed
check "  ... remote at target"  "$(git -C "$rem" rev-parse main)"      "$b"

check "already there"           "$(push_local "$r" main "$rem" "$b")" uptodate
check "absent branch"           "$(push_local "$r" nope "$rem" "$b")" fail

# a local branch the remote head is not an ancestor of is never forced
git checkout -q -b side "$a"; echo c > f; git commit -qam c; c=$(git rev-parse HEAD)
git push -q "$rem" "side:refs/heads/side"
git reset -q --hard "$a"; echo d > f; git commit -qam d
check "diverged refused"        "$(push_local "$r" side "$rem" "$c")" diverged
check "  ... remote left alone" "$(git -C "$rem" rev-parse side)"     "$c"

[ $fail = 0 ] && echo "PASS" || { echo "FAILED"; exit 1; }
