#!/bin/sh
# Feeds the comment cap Write cases inside and outside the workspace root; FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/.." && pwd); G=$H/comment-length.py
T=$(mktemp -d); WS=$T/root/ws; mkdir -p "$WS/src" "$WS/node_modules/x" "$T/plugins"
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
pre() { printf '{"hook_event_name":"PreToolUse","tool_name":"Write","tool_input":{"file_path":"%s","content":"%s"}}' "$1" "$2" \
  | CLAUDE_PROJECT_DIR=$WS python3 "$G" >/dev/null 2>&1; echo $?; }
LONG='// a\n// b\n// c\nconst x = 1\n'
ok "$(pre "$WS/src/a.ts" "$LONG")" 2 "a 3-line comment block in the workspace is refused"
ok "$(pre "$WS/src/a.ts" '// a\n// b\nconst x = 1\n')" 0 "a 2-line block passes"
ok "$(pre "$WS/src/a.md" "$LONG")" 0 "a non-code file is not gated"
ok "$(pre "$WS/node_modules/x/a.ts" "$LONG")" 0 "node_modules is not gated"
ok "$(pre "$T/plugins/a.tsx" "$LONG")" 0 "a file outside the workspace root is not gated"
ok "$(echo 'not json' | python3 "$G" 2>/dev/null; echo $?)" 0 "bad input fails open"
rm -rf "$T"; exit $fail
