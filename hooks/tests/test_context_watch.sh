#!/bin/sh
# Feeds PostToolUse payloads over fake transcripts to context-watch.py; checks when it adds the handover note. FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/../.." && pwd)
T=$(mktemp -d); S="ctx-test-$$"
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
rec() { printf '{"type":"assistant","isSidechain":%s,"message":{"usage":{"input_tokens":%s,"cache_read_input_tokens":%s,"cache_creation_input_tokens":0}}}\n' "$1" 1000 "$(($2 - 1000))" >> "$T/t.jsonl"; }
run() { printf '{"hook_event_name":"PostToolUse","session_id":"%s","transcript_path":"%s","tool_name":"Bash"%s}' "${2:-$S}" "$T/t.jsonl" "$1" | python3.14 "$H/hooks/context-watch.py"; }
note() { run "$@" | grep -o '"additionalContext": "Context is at [0-9]*' | grep -o '[0-9]*$'; }
rec false 500000; ok "$(run)" "" "below 60 % adds nothing"
rec false 620000; ok "$(note)" "62" "past 60 % adds the note with the percent"
ok "$(run | grep -c 'park')" "0" "the same 100k step does not repeat the note"
rec false 630000; ok "$(run)" "" "a later call in the same step adds nothing"
rec false 710000; ok "$(note)" "71" "the next 100k step adds the note again"
rec true 900000; ok "$(run)" "" "a sidechain record is not the main context"
ok "$(run ',"agent_id":"a1"' other-$S)" "" "a subagent's call adds nothing"
ok "$(note '' fresh-$S)" "71" "a session that has not had the note gets it"
rec false 500000; ok "$(note '' fresh-$S)" "" "a drop below 60 %, after a compaction, adds nothing"
rec false 620000; ok "$(note '' fresh-$S)" "62" "a new climb past 60 % after the drop adds the note again"
printf 'not json' | python3.14 "$H/hooks/context-watch.py" > /dev/null 2>&1; ok $? 0 "a malformed payload fails open"
printf '{"session_id":"x","transcript_path":"/nonexistent"}' | python3.14 "$H/hooks/context-watch.py" > /dev/null 2>&1; ok $? 0 "a missing transcript fails open"
rm -rf "$T" "${TMPDIR:-/tmp}"/claude-context-watch-*ctxtest$$* 2>/dev/null
exit $fail
