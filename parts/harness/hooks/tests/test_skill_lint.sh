#!/bin/sh
# Feeds skill-file writes to skill-lint.py; checks what it refuses and lets through. FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/../.." && pwd)
L="$H/hooks/skill-lint.py"
T=$(mktemp -d); mkdir -p "$T/skills/s/references" "$T/skills/s/scripts"; touch "$T/skills/s/scripts/check.py" "$T/skills/s/scripts/cdp.mjs"
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
write() { python3.14 -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Write","tool_input":{"file_path":sys.argv[1],"content":sys.argv[2]}}))' "$1" "$2" | python3.14 "$L" >/dev/null 2>&1; echo $?; }
LONG=$(python3.14 -c 'print("word " * 150)')
ok "$(write "$T/skills/s/SKILL.md" "---
name: s
description: Does one thing. Load it on \"do the thing\".
---
body")" 0 "a skill with a name and a short description passes"
ok "$(write "$T/skills/s/SKILL.md" "---
name: s
---
body")" 2 "a skill with no description is refused"
ok "$(write "$T/skills/s/SKILL.md" "---
name: s
description: $LONG
---")" 2 "a description over the limit is refused"
ok "$(write "$T/skills/s/SKILL.md" "---
name: s
description: >-
  $LONG
  $LONG
---")" 2 "a long folded description is refused"
ok "$(write "$T/skills/s/SKILL.md" "---
name: s
description: $LONG
disable-model-invocation: true
---")" 0 "a skill the model never sees may keep a long description"
HUGE=$(python3.14 -c 'print("word " * 210)')
ok "$(write "$T/skills/s/SKILL.md" "---
name: s
description: $HUGE
disable-model-invocation: true
---")" 2 "a description over 1024 characters is refused for any skill"
ok "$(write "$T/skills/s/SKILL.md" "---
name: s
description: Run it as <name>.
---")" 2 "an angle bracket in a description is refused"
OUT=$(python3.14 -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Write","tool_input":{"file_path":sys.argv[1],"content":sys.argv[2]}}))' "$T/skills/s/SKILL.md" "---
name: s
description: <x> $LONG
---" | python3.14 "$L" 2>&1 >/dev/null)
case "$OUT" in *"angle bracket in the description; the description is"*) echo "ok   a description with both faults names both";; *) echo "FAIL a description with both faults names both: $OUT"; fail=1;; esac
ok "$(write "$T/skills/s/SKILL.md" "---
name: s
description: Run it as <name>.
disable-model-invocation: true
---")" 2 "an angle bracket is refused in a skill the model never sees too"
ok "$(write "$T/skills/s/SKILL.md" "---
name: s
description: >+
  Folded and kept.
---")" 0 "a description in any YAML block style passes"
ok "$(write "$T/skills/s/SKILL.md" "---
name: s
description: >- # folded
  Folded text.
---")" 0 "a block style header with a comment passes"
printf -- '---\nname: s\ndescription: Run it as <name>.\n---\nbody\n' > "$T/skills/s/SKILL.md"
read_it() { python3.14 -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Read","tool_input":{"file_path":sys.argv[1]}}))' "$T/skills/s/SKILL.md" | python3.14 "$L" >/dev/null 2>&1; echo $?; }
ok "$(read_it)" 0 "a Read of a file with an angle bracket in its description passes, so it can be fixed"
printf -- "---\nname: s\ndescription: $HUGE\ndisable-model-invocation: true\n---\n" > "$T/skills/s/SKILL.md"
ok "$(read_it)" 0 "a Read of a user-invoked skill over 1024 characters passes"
printf -- "---\nname: s\ndescription: $LONG\n---\n" > "$T/skills/s/SKILL.md"
ok "$(read_it)" 2 "a Read of a listed skill over its limit is still refused, as before"
ok "$(write "$T/skills/s/references/r.md" 'Run `uv run scripts/check.py` first.')" 2 "a cwd-relative script command in a skill file is refused"
ok "$(write "$T/skills/s/references/r.md" 'Run `node scripts/cdp.mjs $PORT` first.')" 2 "a cwd-relative node script is refused"
ok "$(write "$T/skills/s/references/r.md" 'Run `uv run .claude/parts/p/skills/s/scripts/check.py` first.')" 0 "a script named by its part's path passes"
ok "$(write "$T/skills/s/references/r.md" 'Run `uv run "$HOME"/.claude/parts/p/skills/s/scripts/check.py` first.')" 0 "a user part's script path passes"
ok "$(write "$T/skills/s/references/r.md" 'Example: `exec lisbon policy -- node scripts/kafka-probe.js`.')" 0 "a relative script the skill does not hold, such as one in a service repo, passes"
ok "$(write "$T/docs/notes.md" 'Run `uv run scripts/check.py` first.')" 0 "a file outside a skills folder is not checked"
printf -- '---\nname: s\ndescription: Short.\n---\nbody\n' > "$T/skills/s/SKILL.md"
edit() { python3.14 -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Edit","tool_input":{"file_path":sys.argv[1],"old_string":"Short.","new_string":sys.argv[2]}}))' "$T/skills/s/SKILL.md" "$1" | python3.14 "$L" >/dev/null 2>&1; echo $?; }
ok "$(edit "$LONG")" 2 "an edit that makes the description too long is refused"
ok "$(edit "Still short.")" 0 "an edit that keeps it short passes"
printf -- "---\nname: s\ndescription: $LONG\n---\n" > "$T/skills/s/SKILL.md"
post() { python3.14 -c 'import json,sys; print(json.dumps({"hook_event_name":"PostToolUse","tool_name":"Bash","cwd":sys.argv[1],"tool_input":{"command":"sed -i x skills/s/SKILL.md"}}))' "$T" | python3.14 "$L" | grep -c '"block"'; }
ok "$(post)" 1 "a Bash write that leaves a bad skill file is blocked after the fact"
python3.14 "$L" --all "$T/skills" >/dev/null 2>&1; ok $? 1 "--all exits 1 on a bad skill"
(cd "$T" && python3.14 "$L" --all skills >/dev/null 2>&1); ok $? 1 "--all exits 1 on a bad skill named by a relative folder"
ok "$(python3.14 "$L" --all "$T/nosuch" "$T/skills" 2>/dev/null | grep -c SKILL.md)" 1 "--all lints the folders that exist past one that does not"
printf -- '---\nname: s\ndescription: Short.\n---\n' > "$T/skills/s/SKILL.md"; rm "$T/skills/s/references/r.md" 2>/dev/null
python3.14 "$L" --all "$T/skills" >/dev/null 2>&1; ok $? 0 "--all exits 0 on clean skills"
python3.14 "$L" --all "$T/nosuch" >/dev/null 2>&1; ok $? 2 "--all exits 2 on a folder that does not exist"
python3.14 "$L" --all >/dev/null 2>&1; ok $? 2 "--all exits 2 with no folder"
printf 'not json' | python3.14 "$L" > /dev/null 2>&1; ok $? 0 "a malformed payload fails open"
rm -rf "$T"
exit $fail
