#!/bin/sh
# Drives cleanup.sh on a temp workspace with a fake docker and its own uv cache; prints ok or FAIL per check.
S=$(cd "$(dirname "$0")" && pwd)/cleanup.sh
B=$(cd "$(dirname "$0")/../../board/scripts" && pwd)/board.py
T=$(mktemp -d); W=$T/ws; R=$W/.workspace/board
mkdir -p "$W" "$T/bin" "$T/trash"
printf '#!/bin/sh\nexit 1\n' > "$T/bin/docker"; chmod +x "$T/bin/docker"
export PATH="$T/bin:$PATH" UV_CACHE_DIR="$T/uv-cache" BOARD_TRASH="$T/trash"
unset CLAUDE_CODE_SESSION_ID
cd "$W" || exit 1
b() { uv run "$B" "$@"; }
c() { bash "$S" "$@" > "$T/out" 2>&1; echo $?; }
st() { b show "$1" | sed -n 's/^status: //p'; }
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; cat "$T/out"; fail=1; fi; }

mkdir -p "$R"
b add old blk old.1 --title 'old work' > /dev/null
EV=$R/artifacts/old/blk/old.1/evidence; mkdir -p "$EV"; echo run > "$EV/test-run.md"; echo png > "$EV/shot.png"
b mv old.1 done > /dev/null
sqlite3 "$R/board.db" "update item set since = '2026-01-01 00:00' where id = 'old.1'; update log set at = '2026-01-01 00:00' where item = 'old.1'"
b add agents chore run.1 --title 'cleanup run' > /dev/null; b mv run.1 in-progress > /dev/null

b add old blk old.2 --title 'left in progress' > /dev/null; b mv old.2 in-progress > /dev/null
sqlite3 "$R/board.db" "update item set since = '2026-01-01 00:00' where id = 'old.2'"

mkdir "$R/junk"
ok "$(c run.1)" 1 "a check failing before the run stops it"
ok "$(grep -c 'fails before the run' "$T/out")" 1 "the stop names the failing check"
rmdir "$R/junk"

ok "$(c run.1)" 3 "prune entries with no --yes stop the run"
ok "$(grep -c '^ASK: board prune would move 1 entries' "$T/out")" 1 "the stop prints the ask with the totals"
ok "$(test -f "$EV/shot.png" && echo kept)" kept "nothing moves without --yes"
ok "$(st run.1)" "in progress" "the item stays in progress"

ok "$(c run.1 --yes)" 0 "--yes runs the whole pass"
ok "$(test -f "$EV/shot.png" || echo moved)" moved "the screenshot left the board"
ok "$(find "$T/trash" -name shot.png | wc -l | tr -d ' ')" 1 "the screenshot sits in the Trash folder"
ok "$(test -f "$EV/test-run.md" && echo kept)" kept "the only proof stays"
ok "$(grep -c '^docker: not running' "$T/out")" 1 "a down docker is named, not cleaned"
ok "$(grep -c '^uv cache: ' "$T/out")" 1 "the uv cache line is in the summary"
E=$R/artifacts/agents/chore/run.1/evidence
ok "$(grep -c 'old.2' "$E/stale.txt")" 1 "an item in progress for months is on the stale list"
ok "$(grep -c '^board statuses: 0 landed by prs, 0 closed unmerged, 1 stale' "$T/out")" 1 "the summary counts the stale items"
ok "$(st old.2)" "in progress" "the script moves no stale item itself"
for f in before after prune prune-yes prs stale compact worktrees-prune stale-targets uv-cache-prune summary; do
  ok "$(test -f "$E/$f.txt" && echo y)" y "evidence $f.txt written"
done
ok "$(st run.1)" done "the item closes done"
ok "$(b show run.1 | grep -c 'done.*board prune: moved: 1 entries')" 1 "the done log line carries the summary"

ok "$(c run.1 --yes; grep -c 'nothing to move' "$T/out")" "0
1" "a re-run with nothing to prune still passes"
rm -rf "$T"
[ "$fail" = 0 ] && echo PASS
exit "$fail"
