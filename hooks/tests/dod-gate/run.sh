#!/bin/sh
# Runs dod-gate.py on each case file and checks its exit code; prints FAIL lines and exits 1 on any.
cd "$(dirname "$0")" || exit 1
HOOK=${HOOK:-../../dod-gate.py}
DIR="${TMPDIR:-/tmp}/claude-dod-gate"
clean() { rm -f "$DIR"/t1.json "$DIR"/t-*.json; }
clean
fail=0
n=0
check() { # check <case> <expected exit>
  python3 "$HOOK" < "$1.json" > /dev/null 2>&1; got=$?
  [ "$got" = "$2" ] && echo "ok   $1 exit $got" || { echo "FAIL $1 exit $got, expected $2"; fail=1; }
}
check commit 0; check docsdaily 0; check docsdate 0; check pr 2; check pr 0; check echo 0
check passnoev 2; check passev 0; check defectnofix 2; check jira 2
clean
err=$(printf '{"session_id":"t1","hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"git push origin b"}}' | python3 "$HOOK" 2>&1 >/dev/null); got=$?
printf '%s\n' "$err" | grep -q "Anything that leaves the machine" && echo "ok   push names the leaves-the-machine section" || { echo "FAIL push misses the leaves-the-machine section"; fail=1; }
[ "$(printf '%s\n' "$err" | wc -l)" -le 2 ] && echo "ok   push refusal is a short pointer" || { echo "FAIL push refusal prints more than a pointer"; fail=1; }
stopcase() { # stopcase <label> <bash command> <block|pass>
  n=$((n+1)); t=$(mktemp)
  printf '%s\n' '{"type":"user","message":{"role":"user","content":"look"}}' > "$t"
  python3 -c 'import json,sys; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":sys.argv[1]}}]}}))' "$2" >> "$t"
  printf '%s\n' '{"type":"assistant","message":{"content":[{"type":"text","text":"Done."}]}}' >> "$t"
  o=$(printf '{"session_id":"t-%s","hook_event_name":"Stop","stop_hook_active":false,"transcript_path":"%s"}' "$n" "$t" | python3 "$HOOK")
  case "$o" in *'"decision": "block"'*) got=block;; *) got=pass;; esac
  [ "$got" = "$3" ] && echo "ok   stop after $1: $got" || { echo "FAIL stop after $1: $got, expected $3"; fail=1; }
  rm -f "$t"
}
stopcase "python3 -c" "python3 -c 'print(1)'" pass
stopcase "a redirect to /dev/null" "ls x 2>/dev/null" pass
stopcase "a stdin script naming no code file" "$(printf "python3 - <<'EOF'\nprint(1)\nEOF")" pass
stopcase "a stdin script editing a code file" "$(printf "python3 - <<'EOF'\nopen('src/a.ts','w')\nEOF")" block
stopcase "a stdin script that only reads a code file" "$(printf "python3 - <<'EOF'\nprint(open('src/a.ts').read())\nEOF")" pass
stopcase "a stdin script editing a doc that names a code file" "$(printf "python3 - <<'EOF'\np=open('spec.md','w'); p.write('see src/a.ts')\nEOF")" pass
stopcase "a stdin script writing through a variable path" "$(printf "python3 - <<'EOF'\nfrom pathlib import Path\np=Path('src/a.ts'); p.write_text('x')\nEOF")" block
stopcase "a redirect into a doc" "echo x >> notes.md" pass
stopcase "a redirect into a code file" "echo x > src/a.ts" block
stopcase "a redirect into a scratch code file" "echo x > /private/tmp/scratchpad/a.sh" pass
stopcase "a code script run into a log" "bash run-9.sh > out.log 2>&1" pass
stopcase "tee into a code file" "echo x | tee -a src/a.ts" block
stopcase "sed -i on a code file" "sed -i '' 's/a/b/' src/a.ts" block
stopcase "a local commit alone" "git commit -m 'fix: x'" pass
stopcase "a code edit then a test run" "$(printf "echo x > src/a.ts; npx vitest run > out.log 2>&1")" pass
transcript() { # transcript <file> <row>...
  f=$1; shift; : > "$f"; for r in "$@"; do printf '%s\n' "$r" >> "$f"; done
}
stopon() { # stopon <label> <transcript> <session> <block|pass> [stop_hook_active]
  o=$(printf '{"session_id":"%s","hook_event_name":"Stop","stop_hook_active":%s,"transcript_path":"%s"}' "$3" "${5:-false}" "$2" | python3 "$HOOK")
  case "$o" in *'"decision": "block"'*) got=block;; *) got=pass;; esac
  [ "$got" = "$4" ] && echo "ok   $1: $got" || { echo "FAIL $1: $got, expected $4"; fail=1; }
}
U='{"type":"user","message":{"role":"user","content":"build it"}}'
EDIT_RS='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Edit","input":{"file_path":"/x/a.rs"}}]}}'
EDIT_MD='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Edit","input":{"file_path":"/x/a.md"}}]}}'
TEST='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"cargo test > t.log 2>&1"}}]}}'
TESTER='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Agent","input":{"subagent_type":"tester","prompt":"run the cases"}}]}}'
NOTE='{"type":"user","message":{"role":"user","content":"<task-notification>done</task-notification>"}}'
META='{"type":"user","isMeta":true,"message":{"role":"user","content":"<system-reminder>skill text</system-reminder>"}}'
RESULT='{"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"x","content":"ok"}]}}'
DONE='{"type":"assistant","message":{"content":[{"type":"text","text":"It is done and all tests pass."}]}}'
tr=$(mktemp)
transcript "$tr" "$U" "$EDIT_MD" '{"type":"assistant","message":{"content":[{"type":"text","text":"The doc is fixed."}]}}'
stopon "stop after a doc edit lets the turn end" "$tr" t-d1 pass
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$DONE"
stopon "stop blocks a done claim after unchecked work" "$tr" t-w1 block
stopon "stop lets the second stop through" "$tr" t-w1 pass true
stopon "stop stays quiet within the cooldown" "$tr" t-w1 pass
o=$(printf '{"session_id":"t-s2","hook_event_name":"SubagentStop","stop_hook_active":false,"transcript_path":"%s","agent_transcript_path":"%s"}' "$tr" "$tr" | python3 "$HOOK")
[ -z "$o" ] && echo "ok   SubagentStop passes" || { echo "FAIL SubagentStop blocked"; fail=1; }
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$META" "$DONE"
stopon "a meta row does not end the turn" "$tr" t-w2 block
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$TEST" "$DONE"
stopon "a code edit with a test run passes" "$tr" t-w3 pass
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$TESTER" "$DONE"
stopon "a code edit with a tester subagent passes" "$tr" t-w4 pass
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$NOTE" "$DONE"
stopon "a notification starts a new turn" "$tr" t-w5 pass
rm -f "$tr"
clean
exit $fail
