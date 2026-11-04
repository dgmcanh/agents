#!/bin/sh
# Feeds the attribution gate Write, Edit and Bash cases in a scratch workspace; FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/.." && pwd); G=$H/no-attribution.py
T=$(mktemp -d); WS=$T/ws; mkdir -p "$WS/.claude/skills/x" "$WS/.claude/docs/artifacts" "$WS/docs/mail"
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
pre() { printf '{"hook_event_name":"PreToolUse","tool_name":"%s","tool_input":{"file_path":"%s","%s":"%s"}}' "$1" "$2" "$3" "$4" \
  | CLAUDE_PROJECT_DIR=$WS python3.14 "$G" 2>/dev/null; echo $?; }
TAGGED='- **Rule** (Canh, 2026-10-06): do it.'
ok "$(pre Write "$WS/CLAUDE.md" content "$TAGGED")" 2 "a tag in CLAUDE.md is refused"
ok "$(pre Edit "$WS/.claude/skills/x/SKILL.md" new_string "$TAGGED")" 2 "a tag in a SKILL.md edit is refused"
ok "$(pre Write "$WS/.claude/docs/pr.md" content 'Do it (the user, 2026-01-02).')" 2 "a user tag in .claude/docs is refused"
ok "$(pre Write "$WS/CLAUDE.md" content '- **Rule**: do it.')" 0 "a rule with no tag passes"
ok "$(pre Write "$WS/CLAUDE.md" content 'Pulled (v86, 2026-10-09).')" 0 "a version and date is not a person tag"
ok "$(pre Write "$WS/docs/mail/a.md" content "$TAGGED")" 0 "a topic doc is not a rule file"
ok "$(pre Write "$WS/.claude/docs/artifacts/r.md" content "$TAGGED")" 0 "an artifact is not gated"
ok "$(pre Write "$WS/.workspace/board/artifacts/agents/skills/x/SKILL.md" content "$TAGGED")" 0 "a board run file is not gated"
F=$WS/.claude/skills/x/SKILL.md; printf '%s\n' "$TAGGED" > "$F"
post=$(printf '{"hook_event_name":"PostToolUse","tool_name":"Bash","cwd":"%s","tool_input":{"command":"echo x >> .claude/skills/x/SKILL.md"}}' "$WS" \
  | CLAUDE_PROJECT_DIR=$WS python3.14 "$G" | grep -c '"block"')
ok "$post" 1 "a Bash write that adds a tag is blocked after"
ok "$(echo 'not json' | python3.14 "$G" 2>/dev/null; echo $?)" 0 "bad input fails open"
rm -rf "$T"; exit $fail
