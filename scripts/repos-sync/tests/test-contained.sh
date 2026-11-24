#!/usr/bin/env bash
# Self-check for contained. Builds a two-branch stack, rebases and squash-merges it as a stack merge does.
set -uo pipefail
. "$(cd "$(dirname "$0")/.." && pwd)/lib.sh"

t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
r="$t/repo"; git init -q -b main "$r"; cd "$r"
git config user.email t@t; git config user.name t
printf 'if x:\n    a()\n' > f.py; git add f.py; git commit -qm base; base=$(git rev-parse HEAD)
git checkout -q -b a; printf '\000\001one' > bin; git add bin; git commit -qm a; a=$(git rev-parse HEAD)
git checkout -q -b b; printf 'if x:\n    a()\n    c()\n' > f.py; git commit -qam b; b=$(git rev-parse HEAD)
git checkout -q main; echo m > m; git add m; git commit -qm moved
git cherry-pick -n "$base..$a" >/dev/null; git commit -qm "a (#1)"; sa=$(git rev-parse HEAD)
git cherry-pick -n "$a..$b" >/dev/null; git commit -qm "b (#2)"; sb=$(git rev-parse HEAD)
fail=0
check() { "${@:3}" 2>/dev/null; got=$?; [ "$got" = "$2" ] && echo "ok   $1" || { echo "FAIL $1: got $got want $2"; fail=1; }; }

check "stack bottom, squashed"           0 contained "$r" "$a" "$sa"
check "stack top on the local bottom"    0 contained "$r" "$b" "$sb"
check "top against the bottom's squash"  1 contained "$r" "$b" "$sa"
git checkout -q -b ws "$b"; printf 'if x:\n    a()\nc()\n' > f.py; git commit -qam ws
check "a whitespace-only change"         1 contained "$r" "$(git rev-parse ws)" "$sb"
git checkout -q -b bin2 "$a"; printf '\000\001other' > bin; git commit -qam bin2
check "other binary content"             1 contained "$r" "$(git rev-parse bin2)" "$sa"
git checkout -q -b extra "$b"; echo x > x; git add x; git commit -qm extra
check "a local commit after the merge"   1 contained "$r" "$(git rev-parse extra)" "$sb"
check "unknown merge commit"             1 contained "$r" "$a" "-"
git checkout -q main; printf 'a\nb\nz\n' > u; git add u; git commit -qm u; ub=$(git rev-parse HEAD)
git checkout -q -b del "$ub"; printf 'a\nz\n' > u; git commit -qam del
git checkout -q main; printf 'a\nB\nz\n' > u; git commit -qam "B (#3)"; um=$(git rev-parse HEAD)
echo 'u merge=union' > .gitattributes
check "a union merge in the checkout"    1 contained "$r" "$(git rev-parse del)" "$um"
rm .gitattributes; echo 'u merge=union' > .git/info/attributes
check "a union merge in info/attributes" 1 contained "$r" "$(git rev-parse del)" "$um"

[ $fail = 0 ] && echo "PASS" || { echo "FAILED"; exit 1; }
