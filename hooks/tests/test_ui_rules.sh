#!/bin/sh
# Feeds edit payloads to ui-rules.py; checks it states the UI rules once per session, on UI files only. FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/../.." && pwd)
T=$(mktemp -d); S="ui-test-$$"
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
edit() { printf '{"hook_event_name":"PreToolUse","session_id":"%s","tool_name":"Write","tool_input":{"file_path":"%s","content":"x"}}' "$2" "$1" | python3.14 "$H/hooks/ui-rules.py" | grep -c 'ui-check'; }
ok "$(edit /w/src/server.py $S)" "0" "a non-UI file adds nothing"
ok "$(printf '{"hook_event_name":"PreToolUse","session_id":"r-%s","tool_name":"Read","tool_input":{"file_path":"/w/App.tsx"}}' "$S" | python3.14 "$H/hooks/ui-rules.py" | grep -c ui-check)" "0" "reading a UI file adds nothing"
ok "$(printf '{"hook_event_name":"PreToolUse","session_id":"%s","agent_id":"a1","tool_name":"Write","tool_input":{"file_path":"/w/h.html"}}' "$S" | python3.14 "$H/hooks/ui-rules.py" | grep -c ui-check)" "0" "a subagent's UI edit adds nothing and uses no marker"
ok "$(edit /w/src/App.tsx $S)" "1" "the first UI-file edit states the rules"
ok "$(edit /w/src/theme.css $S)" "0" "a second UI-file edit in the session adds nothing"
ok "$(edit /w/src/page.vue b-$S)" "1" "another session gets the rules on its own first UI edit"
touch "$T/style.scss"
bash() { printf '{"hook_event_name":"PostToolUse","session_id":"%s","cwd":"%s","tool_name":"Bash","tool_input":{"command":"%s"}}' "$2" "$T" "$1" | python3.14 "$H/hooks/ui-rules.py" | grep -c 'ui-check'; }
ok "$(bash "sed -i '' s/a/b/ style.scss" c-$S)" "1" "a Bash write to a UI file states the rules"
ok "$(bash "cat notes.txt" d-$S)" "0" "a Bash call touching no UI file adds nothing"
touch "$T/board.html"
ok "$(bash "grep x board.html" e-$S)" "0" "the generated work-board page is not a UI edit"
mkdir -p "$T/app"; touch "$T/app/board.html"
ok "$(bash "sed -i x app/board.html" f-$S)" "1" "an app page named board.html is still a UI edit"
printf 'not json' | python3.14 "$H/hooks/ui-rules.py" > /dev/null 2>&1; ok $? 0 "a malformed payload fails open"
rm -rf "$T" "${TMPDIR:-/tmp}"/claude-ui-rules-*uitest$$* 2>/dev/null
exit $fail
