#!/bin/sh
# Feeds edits, reads and Bash calls on a part to lookup-gate.py; checks what it refuses, lets through and says ahead.
H=$(cd "$(dirname "$0")/../.." && pwd)
L="$H/hooks/lookup-gate.py"
T=$(cd "$(mktemp -d)" && pwd -P)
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
# note <Read|Bash> <file or command> [bash commands...]: a finished call of session $S; prints note, silent or the fault
note() {
  tool=$1 v=$2; shift 2
  hook "$T/src/other/notes.md" "$@" >/dev/null
  python3.14 -c 'import json,sys
tool, v, t, s, a, cwd = sys.argv[1:]
print(json.dumps({"hook_event_name":"PostToolUse","tool_name":tool,"session_id":s,"cwd":cwd,"transcript_path":t,"tool_input":{"file_path" if tool=="Read" else "command":v},**({"agent_id":a} if a else {})}))' "$tool" "$v" "$T/t.jsonl" "$S" "${A:-}" "${C:-$T/src}" | TMPDIR="$T" python3.14 "$L" >"$T/out" 2>"$T/err"
  code=$?
  if [ $code != 0 ]; then echo "exit $code"; elif [ ! -s "$T/out" ]; then echo silent; else
    python3.14 -c 'import json,sys
o = json.load(open(sys.argv[1]))["hookSpecificOutput"]
said = o["hookEventName"] == "PostToolUse" and all(f"handbook {c}" in o["additionalContext"] for c in ("find", "status"))
print("note" if said else o)' "$T/out"
  fi
}
S=s1; ok "$(note Read "$P")" note "the first read of a part's source states the lookups"
ok "$(note Read "$P")" silent "a second read in the same session does not repeat it"
S=s2; ok "$(note Bash "cat parts/p/rules/p.md | head")" note "a command that names a part file states the lookups"
S=s3; ok "$(note Bash "cd $T/src/parts/p && ls")" note "a command that enters a part's folder states the lookups"
S=s4; ok "$(note Bash "cd $T && cat src/parts/p/part.toml")" note "a path under a folder the command enters is found"
S=s11; ok "$(note Bash "cd $T/src/parts && cat p/rules/p.md")" note "a part named from inside the parts folder is found"
S=s12; ok "$(C="$T/ws" note Bash "git -C $T/src log --oneline -- parts/p")" note "a part named after git -C is found"
S=s13; hook "$T/src/other/notes.md" >/dev/null
python3.14 -c 'import json,sys; print(json.dumps({"hook_event_name":"PostToolUse","tool_name":"Read","session_id":"s13","transcript_path":sys.argv[2],"tool_input":{"file_path":sys.argv[1]}}))' "$P" "$T/t.jsonl" >"$T/in"
for n in 1 2 3 4 5 6 7 8; do TMPDIR="$T" python3.14 "$L" <"$T/in" >"$T/par.$n" & done; wait
ok "$(cat "$T"/par.* | grep -c additionalContext)" 1 "reads that finish together get one note"
S=s5; ok "$(note Read "$P" "handbook find x; handbook status")" silent "nothing is stated once the lookups ran"
S=s6; ok "$(note Bash "handbook find x; handbook status; cat parts/p/part.toml")" silent "a command that runs the lookups itself is not told to"
S=s7; ok "$(note Read "$P" "handbook find x")" note "one lookup alone still gets the note"
S=s8; ok "$(note Read "$T/ws/.claude/skills/s/rules/p.md")" silent "a part read through a scope's link is a use, not a change"
S=s9; ok "$(note Bash "ls parts other; cat other/notes.md")" silent "a command that reaches no part is silent"
S=s10; ok "$(A=agent-1 note Read "$P")" silent "a subagent is not told"
ok "$(note Read "$P")" note "a subagent's read leaves the main session its note"
rm -rf "$T"
exit $fail
