#!/bin/sh
# Feeds the counting guard Write cases; FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/.." && pwd); G=$H/no-counting.py
T=$(mktemp -d); WS=$T/root/ws; mkdir -p "$WS/src"
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
run() { printf '{"session_id":"nc-test","hook_event_name":"PreToolUse","tool_name":"Write","tool_input":{"file_path":"%s","content":"%s"}}' "$1" "$2" \
  | CLAUDE_PROJECT_DIR=$WS python3.14 "$G" 2>&1 >/dev/null; echo "exit $?"; }
pre() { run "$1" "$2" | sed -n 's/^exit //p'; }
ok "$(pre "$WS/src/a.md" 'It lists the five routes.')" 2 "a count in words is refused"
ok "$(pre "$WS/src/a.md" 'It lists the 6 items.')" 2 "a count in digits is refused"
ok "$(pre "$WS/src/a.md" 'Run all 12 remaining tests.')" 2 "a count in digits with an adjective is refused"
ok "$(pre "$WS/src/a.md" 'Read the 300 error, warning and info messages.')" 2 "a count before a list of nouns is refused"
ok "$(pre "$WS/src/a.md" 'Restart both services.')" 2 "both before a noun is refused"
ok "$(pre "$WS/src/a.md" 'It takes a handful of calls.')" 2 "a handful of is refused"
ok "$(pre "$WS/src/a.ts" '// the six routes\nconst x = 1\n')" 2 "a count in a code comment is refused"
ok "$(pre "$WS/src/a.ts" '// the catch-all 404 route\nconst x = 1\n')" 2 "a bare status code before a noun is refused"
ok "$(run "$WS/src/a.ts" '// the catch-all 404 route\nconst x = 1\n' | grep -c 'goes in backticks')" 1 "the refusal says a code goes in backticks"
ok "$(pre "$WS/src/a.ts" '// the catch-all `404` route\nconst x = 1\n')" 0 "a status code in backticks passes in a comment"
ok "$(pre "$WS/src/a.md" 'It answers the `500` error and its `403` answer.')" 0 "a status code in backticks passes in a doc"
ok "$(pre "$WS/src/a.md" 'It allows 3 attempts in 30 seconds.')" 0 "a figure with its unit passes"
ok "$(pre "$WS/src/a.ts" 'const routes = \"the five routes\"\n')" 0 "a string in code is not a comment"
ok "$(echo 'not json' | python3.14 "$G" 2>/dev/null; echo $?)" 0 "bad input fails open"
rm -f "${TMPDIR:-/tmp}/claude-no-counting-nctest"
rm -rf "$T"; exit $fail
