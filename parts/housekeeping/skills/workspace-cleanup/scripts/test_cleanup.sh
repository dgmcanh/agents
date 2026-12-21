#!/bin/sh
# Drives cleanup.sh on a temp workspace with a fake docker and its own uv cache; prints ok or FAIL per check.
S=$(cd "$(dirname "$0")" && pwd)/cleanup.sh
T=$(mktemp -d); W=$T/ws; E=$T/evidence
mkdir -p "$W" "$T/bin" "$T/.handbook/parts/sample/bin" "$T/.handbook/parts/plain"
printf '#!/bin/sh\nexit 1\n' > "$T/bin/docker"; chmod +x "$T/bin/docker"
# a store part that declares a stale-tree script, echoing its args, and one whose build.toml declares none
printf 'stale = "bin/stale.py"\n' > "$T/.handbook/parts/sample/build.toml"
printf 'import sys\nprint("tree\\t" + " ".join(sys.argv[1:]))\n' > "$T/.handbook/parts/sample/bin/stale.py"
printf 'checks = []\n' > "$T/.handbook/parts/plain/build.toml"
export UV_PYTHON_INSTALL_DIR="$(uv python dir)"
export PATH="$T/bin:$PATH" UV_CACHE_DIR="$T/uv-cache" HOME="$T"
cd "$W" || exit 1
c() { bash "$S" "$@" > "$T/out" 2>&1; echo $?; }
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; cat "$T/out"; fail=1; fi; }

ok "$(c "$E")" 0 "the whole pass runs with no approval flag"
ok "$(grep -c '^docker: not running' "$T/out")" 1 "a down docker is named, not cleaned"
ok "$(grep -c '^uv cache: ' "$T/out")" 1 "the uv cache line is in the summary"
ok "$(grep -c '^disk free: ' "$T/out")" 1 "the disk free line is in the summary"
for f in worktrees-prune stale-sample uv-cache-prune summary; do
  ok "$(test -f "$E/$f.txt" && echo y)" y "evidence $f.txt written"
done
ok "$(grep -c '^sample build trees: 1 found' "$T/out")" 1 "a part's declared stale-tree pass is counted in the summary"
ok "$(test -f "$E/stale-plain.txt" && echo y)" "" "a part that declares no stale-tree script runs no pass"

printf '{"items":[{"id":"t.1","status":"done"}]}' > "$T/items.json"
c "$E" "$T/items.json" > /dev/null
ok "$(grep -c "tree	. --statuses $T/items.json" "$E/stale-sample.txt")" 1 "the pass hands the workspace and the item list to the declared script"
rm -rf "$T"
[ "$fail" = 0 ] && echo PASS
exit "$fail"
