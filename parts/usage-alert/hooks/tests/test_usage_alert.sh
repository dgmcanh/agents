#!/bin/sh
# Feeds the usage alert opt-ins and usage levels; FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/.." && pwd); G=$H/usage-alert.py
T=$(mktemp -d); export CLAUDE_CONFIG_DIR=$T; mkdir -p "$T/state"
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
usage() { printf '{"five_hour":50,"seven_day":%s}' "$1" > "$T/state/rate-limits.json"; }
fire() { printf '{"session_id":"%s","hook_event_name":"PostToolUse","tool_name":"Bash"}' "$1" | python3.14 "$G" | grep -c 'park'; }
usage 25
ok "$(fire s-1)" 0 "a session that never opted in hears nothing, whatever the usage"
CLAUDE_CODE_SESSION_ID=s-1 python3.14 "$G" set 20 >/dev/null
usage 19
ok "$(fire s-1)" 0 "an opted-in session below its level hears nothing"
usage 20
ok "$(fire s-1)" 1 "an opted-in session at its level is told to park"
usage 23
ok "$(fire s-1)" 1 "an opted-in session past its level is told again on a later call"
ok "$(fire s-2)" 0 "another session's opt-in does not reach this one"
ok "$(printf '{"session_id":"s-1","agent_id":"a-9","hook_event_name":"PostToolUse"}' | python3.14 "$G" | grep -c park)" 0 "a subagent of the opted-in session hears nothing"
reads() { printf '{"session_id":"%s"}' "$1" | python3.14 -c "import runpy, sys; sys.addaudithook(lambda e, a: e == 'open' and 'rate-limits' in str(a[0]) and print('READ')); sys.argv = ['$G']; runpy.run_path('$G', run_name='__main__')" | grep -c READ; }
ok "$(reads s-2)" 0 "the usage file is never opened for a session that did not opt in"
ok "$(reads s-1)" 1 "the usage file is opened for the opted-in session"
CLAUDE_CODE_SESSION_ID=../x python3.14 "$G" set 20 >/dev/null
ok "$(ls "$T/state" | grep -c '^x.json$')" 0 "a session id with a path in it stays inside the opt-in folder"
ok "$(env -u CLAUDE_CODE_SESSION_ID python3.14 "$G" set 20 >/dev/null 2>&1; echo $?)" 1 "set outside a Claude Code session is refused"
CLAUDE_CODE_SESSION_ID=s-1 python3.14 "$G" clear >/dev/null
ok "$(fire s-1)" 0 "a cleared session hears nothing"
CLAUDE_CODE_SESSION_ID=s-3 python3.14 "$G" set 20 >/dev/null; rm "$T/state/rate-limits.json"
ok "$(printf '{"session_id":"s-3"}' | python3.14 "$G"; echo $?)" 0 "no usage file yet fails open"
ok "$(echo 'not json' | python3.14 "$G" 2>/dev/null; echo $?)" 0 "bad input fails open"
rm -rf "$T"; exit $fail
