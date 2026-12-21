#!/bin/sh
# Drives cleanup.sh on a temp workspace with a fake docker and its own uv cache; prints ok or FAIL per check.
S=$(cd "$(dirname "$0")" && pwd)/cleanup.sh
T=$(mktemp -d); W=$T/ws; E=$T/evidence
mkdir -p "$W" "$T/bin"
printf '#!/bin/sh\nexit 1\n' > "$T/bin/docker"; chmod +x "$T/bin/docker"
export PATH="$T/bin:$PATH" UV_CACHE_DIR="$T/uv-cache"
cd "$W" || exit 1
c() { bash "$S" "$@" > "$T/out" 2>&1; echo $?; }
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; cat "$T/out"; fail=1; fi; }

ok "$(c "$E")" 0 "the whole pass runs with no approval flag"
ok "$(grep -c '^docker: not running' "$T/out")" 1 "a down docker is named, not cleaned"
ok "$(grep -c '^uv cache: ' "$T/out")" 1 "the uv cache line is in the summary"
ok "$(grep -c '^disk free: ' "$T/out")" 1 "the disk free line is in the summary"
for f in worktrees-prune stale-targets uv-cache-prune summary; do
  ok "$(test -f "$E/$f.txt" && echo y)" y "evidence $f.txt written"
done

mkdir -p "$W/.workspace/board/artifacts/t/blk/t.1/target"; touch "$W/.workspace/board/artifacts/t/blk/t.1/target/CACHEDIR.TAG"
printf '{"items":[{"id":"t.1","status":"done"}]}' > "$T/items.json"
c "$E" "$T/items.json" > /dev/null
ok "$(grep -c 't.1 (done)' "$E/stale-targets.txt")" 1 "a build tree in a board item shows that item's status from the item list"
rm -rf "$T"
[ "$fail" = 0 ] && echo PASS
exit "$fail"
