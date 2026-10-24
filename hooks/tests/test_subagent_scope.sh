#!/bin/sh
# Feeds Agent calls to the subagent-scope hook and checks which types it refuses; FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/../.." && pwd)
fail=0
code() { printf '%s' "$1" | python3.14 "$H/hooks/subagent-scope.py" > /dev/null 2>&1; echo $?; }
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
call() { printf '{"hook_event_name":"PreToolUse","tool_name":"Agent","tool_input":{"subagent_type":"%s","description":"d","prompt":"p"}}' "$1"; }
for t in Explore Plan fork developer architect caveman:cavecrew-builder caveman:cavecrew-investigator; do
  ok "$(code "$(call "$t")")" 2 "$t is refused"
done
for t in tester reviewer researcher general-purpose claude-code-guide caveman:cavecrew-reviewer; do
  ok "$(code "$(call "$t")")" 0 "$t is allowed"
done
ok "$(code '{"tool_name":"Agent","tool_input":{"description":"d","prompt":"p"}}')" 0 "no type, the default fresh agent, is allowed"
ok "$(code 'not json')" 0 "a malformed payload fails open"
ok "$(code '{"tool_name":"Agent","tool_input":{"subagent_type":"reviewer","name":"rev-1","prompt":"p"}}')" 2 "a named spawn, a teammate when agent teams are on, is refused"
ok "$(code '{"tool_name":"Agent","tool_input":{"subagent_type":"tester","team_name":"t","prompt":"p"}}')" 2 "a team_name spawn is refused"
ok "$(code '{"tool_name":"Agent","tool_input":{"subagent_type":"tester","name":"","prompt":"p"}}')" 0 "an empty name is allowed"
ok "$(call Explore | python3.14 "$H/hooks/subagent-scope.py" 2>&1 >/dev/null | grep -c '^Refused: .*researcher.*tester.*reviewer')" 1 "the refusal names the allowed types"
exit $fail
