#!/bin/sh
# Feeds part-file edits to lookup-gate.py with a transcript of Bash calls; checks what it refuses and lets through.
H=$(cd "$(dirname "$0")/../.." && pwd)
L="$H/hooks/lookup-gate.py"
T=$(mktemp -d)
mkdir -p "$T/src/parts/p/rules" "$T/src/parts/bare" "$T/src/loose" "$T/src/other" "$T/ws/.claude/skills"
touch "$T/src/parts/p/part.toml" "$T/src/loose/part.toml"
ln -s ../../../src/parts/p "$T/ws/.claude/skills/s"
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
# hook <file> [bash commands...]: writes the commands as the session's Bash calls, runs the hook, keeps its stderr in $T/err
hook() {
  f=$1; shift
  python3.14 -c 'import json,sys
with open(sys.argv[1], "w") as out:
    for c in sys.argv[2:]:
        out.write(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": c}}]}}) + "\n")' "$T/t.jsonl" "$@"
  python3.14 -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Edit","transcript_path":sys.argv[2],"tool_input":{"file_path":sys.argv[1]},**({"agent_id":sys.argv[3]} if sys.argv[3] else {})}))' "$f" "${X:-$T/t.jsonl}" "${A:-}" | python3.14 "$L" >/dev/null 2>"$T/err"
  echo $?
}
P="$T/src/parts/p/rules/p.md"
ok "$(hook "$P")" 2 "a part edit with no Handbook lookup is refused"
ok "$(grep -c 'handbook find.*handbook status' "$T/err")" 1 "the refusal names both lookups on stderr"
ok "$(hook "$P" "handbook find 'probe'")" 2 "handbook find alone is not enough"
ok "$(hook "$P" "handbook status")" 2 "handbook status alone is not enough"
ok "$(hook "$P" "handbook find 'probe' | head" "cd /x && handbook status --json > s.json")" 0 "find and status both ran"
ok "$(hook "$P" "handbook --root /w find x" "handbook --user status")" 0 "a scope flag before the subcommand still counts"
ok "$(hook "$P" "echo find handbook; echo status handbook")" 2 "a mention in another command does not count"
ok "$(hook "$P" "echo 'handbook find x'" "handbook status")" 2 "a quoted mention does not count"
for form in "cat q | handbook find x" "cd /w
handbook find x" 'x=$(handbook find x)' "cd /w;handbook find x" "/usr/local/bin/handbook find x" "sh -c 'handbook find x'" "env X=1 handbook find x"; do
  ok "$(hook "$P" "$form" "handbook status")" 0 "handbook find counts in: $(echo "$form" | tr '\n' '/')"
done
ok "$(hook "$T/ws/.claude/skills/s/rules/p.md")" 2 "a part file reached through a link is a part file"
ok "$(hook "$T/src/parts/p/part.toml")" 2 "the manifest is a part file"
ok "$(hook "$T/src/parts/bare/x.md")" 0 "a parts folder with no part.toml is not a part"
ok "$(hook "$T/src/loose/x.md")" 0 "a part.toml outside a parts folder is not a part"
ok "$(hook "$T/src/other/notes.md")" 0 "a file outside any part passes"
ok "$(A=agent-1 hook "$P")" 0 "a subagent's edit passes, as the other gates let a subagent through"
ok "$(X="$T/missing.jsonl" hook "$P")" 0 "an unreadable transcript lets the edit through"
rm -rf "$T"
exit $fail
