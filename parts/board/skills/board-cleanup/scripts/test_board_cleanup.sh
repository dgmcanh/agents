#!/bin/sh
# Drives board-cleanup.sh on a temp workspace; prints ok or FAIL per check.
S=$(cd "$(dirname "$0")" && pwd)/board-cleanup.sh
T=$(mktemp -d); W=$T/ws; R=$W/.workspace/board
mkdir -p "$W"
unset CLAUDE_CODE_SESSION_ID
cd "$W" || exit 1
b() { qboard "$@"; }
# an item's moves are the times in its log; the field file keeps the time it was added
old() { sed -i '' -E 's/"at":"[^"]*"/"at":"2026-01-01T00:00:00.000Z"/; s/^since = .*/since = "2026-01-01T00:00:00.000Z"/' "$R/items/old/$1.log.jsonl" "$R/items/old/$1.toml"; }
c() { bash "$S" "$@" > "$T/out" 2>&1; echo $?; }
st() { b show "$1" | sed -n 's/^status: //p'; }
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; cat "$T/out"; fail=1; fi; }

qboard init "$W" > /dev/null
b add old blk old.1 --title 'old work' > /dev/null
EV=$R/artifacts/old/blk/old.1/evidence; mkdir -p "$EV"; echo run > "$EV/test-run.md"; echo png > "$EV/shot.png"
b mv old.1 done > /dev/null
old old.1
b add ws chore run.1 --title 'cleanup run' > /dev/null; b mv run.1 in-progress > /dev/null

b add old blk old.2 --title 'left in progress' > /dev/null; b mv old.2 in-progress > /dev/null
old old.2

mkdir "$R/junk"
ok "$(c run.1)" 1 "a check failing before the run stops it"
ok "$(grep -c 'fails before the run' "$T/out")" 1 "the stop names the failing check"
rmdir "$R/junk"

ok "$(c run.1)" 0 "the whole pass, prune included, runs with no approval flag"
ok "$(test -f "$EV/shot.png" || echo deleted)" deleted "the screenshot is deleted"
ok "$(test -f "$EV/test-run.md" && echo kept)" kept "the only proof stays"
E=$R/artifacts/ws/chore/run.1/evidence
ok "$(grep -c 'old.2' "$E/stale.txt")" 1 "an item in progress for months is on the stale list"
ok "$(grep -c '^board statuses: 0 landed by prs, 0 closed unmerged, 1 stale' "$T/out")" 1 "the summary counts the stale items"
ok "$(grep -c '^board prune: deleted: 1 entries' "$T/out")" 1 "the summary names what the prune deleted"
ok "$(st old.2)" "in progress" "the script moves no stale item itself"
ok "$(st run.1)" "in progress" "the cleanup item stays with its caller"
for f in board-before board-after prune prune-yes prs stale compact board-summary; do
  ok "$(test -f "$E/$f.txt" && echo y)" y "evidence $f.txt written"
done
ok "$(grep -c '"old.2"' "$E/items.json")" 1 "the item list for later passes holds every item"

ok "$(c run.1; grep -c 'nothing to delete' "$T/out")" "0
1" "a re-run with nothing to prune still passes"
rm -rf "$T"
[ "$fail" = 0 ] && echo PASS
exit "$fail"
