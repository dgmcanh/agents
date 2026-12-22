#!/bin/sh
# Runs keep-awake.sh with stand-ins for claude, caffeinate and sleep; FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d); mkdir "$T/bin"; cp "$H/keep-awake.sh" "$T/"
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
cat > "$T/bin/claude" <<'S'
#!/bin/sh
n=$(($(cat "$C/reads" 2>/dev/null || echo 0) + 1)); echo $n > "$C/reads"
if [ -f "$C/list.$n" ]; then cat "$C/list.$n"; else echo '[]'; fi
S
printf '#!/bin/sh\necho held >> "$C/holds"\n' > "$T/bin/caffeinate"
printf '#!/bin/sh\necho $PPID >> "$C/watchers"\nexec /bin/sleep 0.05\n' > "$T/bin/sleep"
chmod +x "$T/bin"/*; export PATH="$T/bin:$PATH"
# each argument is one read of the session list; every read past the last is an empty list, which ends the watcher
lists() { C=$(mktemp -d "$T/case.XXXX"); export C; : > "$C/holds"; i=0; for l in "$@"; do i=$((i + 1)); echo "$l" > "$C/list.$i"; done; }
lists; caffeinate; sleep # macOS checks a new program on its first run, which is slow
# waits up to 5 s for the holds a case wants, since a hold runs in the background
held() { n=0; while [ "$(grep -c held "$C/holds")" -lt "$1" ] && [ $n -lt 50 ]; do n=$((n + 1)); /bin/sleep 0.1; done; /bin/sleep 0.2; grep -c held "$C/holds"; }
watch() { want=$1; what=$2; shift 2; lists "$@"; sh "$T/keep-awake.sh" watch 2>/dev/null; ok "$(held "$want")" "$want" "$what"; }
idle='{"pid":1,"status":"idle"}'; busy='{"pid":1,"status":"busy"}'
watch 0 "every session idle: the Mac may sleep" "[$idle,$idle]"
watch 1 "one busy session among idle ones holds the Mac awake" "[$idle,$busy]"
watch 0 "a session waiting on the person: the Mac may sleep" '[{"pid":1,"status":"waiting"}]'
watch 1 "a headless run, listed with no status, holds the Mac awake" '[{"pid":1}]'
watch 1 "a background session between steps of its work holds the Mac awake" '[{"pid":1,"status":"idle","state":"working"}]'
watch 0 "a finished background session: the Mac may sleep" '[{"pid":1,"status":"idle","state":"done"}]'
watch 1 "a failed read does not end the watch" 'not json' "[$busy]"
watch 0 "a listed session with no process left ends the watch" '[{"state":"blocked"}]' "[$busy]"
lists; for i in $(seq 200); do echo "[$idle]" > "$C/list.$i"; done
mkdir "$T/a" "$T/b"; for d in a a b; do CLAUDE_CONFIG_DIR=$T/$d sh "$T/keep-awake.sh"; done
ok "$(held 3)" 3 "each prompt holds the Mac awake at once"
/bin/sleep 1; ok "$(sort -u "$C/watchers" | grep -c .)" 2 "the prompts of one account share a watcher, another account has its own"
rm -f "$C"/list.*; /bin/sleep 1; rm -rf "$T"; exit $fail
