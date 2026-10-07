#!/bin/sh
# Builds a served repo and a dev worktree, lands a commit, then checks the refusals; prints FAIL lines and exits 1 on any.
HERE=$(cd "$(dirname "$0")" && pwd); L=${L:-$HERE/land.sh}
T=$(mktemp -d); SERVED=$T/served; DEV=$T/dev; CREW=$T/board
python3 "$HERE/../../board/scripts/board.py" --root "$CREW" add t b X-1 --title x > /dev/null
git init -q "$SERVED" && cd "$SERVED" || exit 1
git config user.email t@t; git config user.name t
printf 'a\n' > a.ts; seq 10 > a.test.ts; git add -A; git commit -qm 'chore: base'
git worktree add -q "$DEV" -b dev
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
printf 'b\n' > "$DEV/a.ts"
IDS="X-1" bash "$L" "$DEV" "$SERVED" "$CREW" 'fix: b' a.ts > "$T/out1" 2>&1; ok $? 0 "a land exits 0"
ok "$(git -C "$SERVED" log -1 --format=%s)" "fix: b" "the served head carries the commit"
ok "$(git -C "$DEV" rev-parse HEAD)" "$(git -C "$SERVED" rev-parse HEAD)" "the dev branch is reset to the served head"
ok "$(grep -c "^landed: \|^status: testing" "$CREW/t/b/X-1/item.md")" "2" "the board item is landed and testing"
printf 'x\n' > "$DEV/a.test.ts"
bash "$L" "$DEV" "$SERVED" "$CREW" 'fix: t' a.test.ts > "$T/out2" 2>&1; ok $? 1 "a test file losing lines exits 1"
ok "$(git -C "$DEV" log -1 --format=%s)" "fix: b" "nothing is committed on the refusal"
ALLOW_TEST_LOSS=1 bash "$L" "$DEV" "$SERVED" "$CREW" 'fix: t' a.test.ts > "$T/out2b" 2>&1; ok $? 0 "ALLOW_TEST_LOSS lands it"
printf 'served\n' > "$SERVED/a.ts"; git -C "$SERVED" commit -qam 'fix: served'
printf 'dev\n' > "$DEV/a.ts"
bash "$L" "$DEV" "$SERVED" "$CREW" 'fix: c' a.ts > "$T/out3" 2>&1; ok $? 1 "a conflict exits 1"
ok "$(git -C "$SERVED" status --short | wc -l | tr -d ' ')" "0" "the served tree is clean after the abort"
ok "$(git -C "$SERVED" log -1 --format=%s)" "fix: served" "the served head is unchanged"
rm -rf "$T"; exit $fail
