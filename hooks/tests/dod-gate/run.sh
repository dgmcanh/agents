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
  python3.14 "$HOOK" < "$1.json" > /dev/null 2>&1; got=$?
  [ "$got" = "$2" ] && echo "ok   $1 exit $got" || { echo "FAIL $1 exit $got, expected $2"; fail=1; }
}
check commit 0; check docsdaily 0; check docsdate 0; check pr 2; check pr 0; check echo 0
check passnoev 2; check passev 0; check defectnofix 2; check jira 2; check jirasprint 0
clean
err=$(printf '{"session_id":"t1","hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"git push origin b"}}' | python3.14 "$HOOK" 2>&1 >/dev/null); got=$?
printf '%s\n' "$err" | grep -q "Anything that leaves the machine" && echo "ok   push names the leaves-the-machine section" || { echo "FAIL push misses the leaves-the-machine section"; fail=1; }
printf '%s\n' "$err" | grep -q '^- ' && echo "ok   push refusal lists the section's items" || { echo "FAIL push refusal lists no items"; fail=1; }
stopcase() { # stopcase <label> <bash command> <block|pass>
  n=$((n+1)); t=$(mktemp)
  printf '%s\n' '{"type":"user","message":{"role":"user","content":"look"}}' > "$t"
  python3.14 -c 'import json,sys; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":sys.argv[1]}}]}}))' "$2" >> "$t"
  printf '%s\n' '{"type":"assistant","message":{"content":[{"type":"text","text":"Done."}]}}' >> "$t"
  o=$(printf '{"session_id":"t-%s","hook_event_name":"Stop","stop_hook_active":false,"transcript_path":"%s"}' "$n" "$t" | python3.14 "$HOOK")
  case "$o" in *'"decision": "block"'*) got=block;; *) got=pass;; esac
  [ "$got" = "$3" ] && echo "ok   stop after $1: $got" || { echo "FAIL stop after $1: $got, expected $3"; fail=1; }
  rm -f "$t"
}
t=$(mktemp); printf '%s\n' '{"type":"user","message":{"role":"user","content":"look"}}' '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"echo x > src/a.ts"}}]}}' > "$t"
o=$(python3.14 -c 'import json,sys; print(json.dumps({"session_id":"t-lag","hook_event_name":"Stop","stop_hook_active":False,"transcript_path":sys.argv[1],"last_assistant_message":"Done."}))' "$t" | python3.14 "$HOOK")
case "$o" in *'"decision": "block"'*) echo "ok   stop reads the final reply from the payload";; *) echo "FAIL stop misses a final reply the transcript lacks"; fail=1;; esac; rm -f "$t"
stopcase "a hook test script" "echo x > src/a.ts; sh hooks/tests/test_confidence_gate.sh" pass
stopcase "a hook test runner" "echo x > src/a.ts; sh hooks/tests/dod-gate/run.sh" pass
stopcase "a hook test script run by path" "echo x > src/a.ts; ./hooks/tests/test_confidence_gate.sh" pass
stopcase "reading a test script" "echo x > src/a.ts; cat hooks/tests/test_x.sh" block
stopcase "staging a test runner" "echo x > src/a.ts; git add tests/e2e/run.sh" block
stopcase "python3 -c" "python3 -c 'print(1)'" pass
stopcase "a redirect to /dev/null" "ls x 2>/dev/null" pass
stopcase "a stdin script naming no code file" "$(printf "python3 - <<'EOF'\nprint(1)\nEOF")" pass
stopcase "a stdin script editing a code file" "$(printf "python3 - <<'EOF'\nopen('src/a.ts','w')\nEOF")" block
stopcase "a stdin script on a versioned interpreter editing a code file" "$(printf "python3.14 - <<'EOF'\nopen('src/a.ts','w')\nEOF")" block
stopcase "a stdin script under uv run editing a code file" "$(printf "uv run python - <<'EOF'\nopen('src/a.ts','w')\nEOF")" block
stopcase "a stdin script that only reads a code file" "$(printf "python3 - <<'EOF'\nprint(open('src/a.ts').read())\nEOF")" pass
stopcase "a stdin script editing a doc that names a code file" "$(printf "python3 - <<'EOF'\np=open('spec.md','w'); p.write('see src/a.ts')\nEOF")" pass
stopcase "a stdin script writing through a variable path" "$(printf "python3 - <<'EOF'\nfrom pathlib import Path\np=Path('src/a.ts'); p.write_text('x')\nEOF")" block
stopcase "a redirect into a doc" "echo x >> notes.md" pass
stopcase "a redirect into a code file" "echo x > src/a.ts" block
stopcase "a redirect into a scratch code file" "echo x > /private/tmp/scratchpad/a.sh" pass
stopcase "a code script run into a log" "bash run-9.sh > out.log 2>&1" pass
stopcase "tee into a code file" "echo x | tee -a src/a.ts" block
stopcase "sed -i on a code file" "sed -i '' 's/a/b/' src/a.ts" block
stopcase "GNU sed -i with -e on a code file" "sed -i.bak -e 's/a/b/' src/a.ts" block
stopcase "sed -E -i on a code file after a doc read" "cat notes.md; sed -E -i '' 's/a/b/' src/a.ts" block
stopcase "sed -i on a doc whose script names a code file" "sed -i '' 's/x/see kafka\/invoice-service.tf:75/' notes.md" pass
stopcase "sed -i on a doc, then a read of a code file" "sed -i '' 's/a/b/' notes.md && cat src/a.ts" pass
stopcase "sed -i on a doc with a comment naming a code file" "sed -i '' 's/a/b/' notes.md # see src/a.ts" pass
stopcase "a comment line, then sed -i on a code file" "$(printf "# fix it, don't skip\nsed -i '' 's/a/b/' src/a.ts")" block
stopcase "sed -i on a variable holding a code file" "F=src/a.ts; sed -i '' 's/a/b/' \$F" block
stopcase "sed -i in a loop over code files" "for f in a.ts b.ts; do sed -i '' 's/x/y/' \"\$f\"; done" block
stopcase "sed -i inside bash -c" "bash -c 'sed -i \"\" \"s/a/b/\" src/a.ts'" block
stopcase "sed -i inside backticks" "x=\`sed -i '' 's/a/b/' src/a.ts\`" block
stopcase "xargs sed -i over code files" "git ls-files '*.ts' | xargs sed -i '' 's/a/b/'" block
stopcase "find -exec sed -i over code files" "find src -name '*.ts' -exec sed -i '' 's/a/b/' {} +" block
stopcase "BSD sed -I on a code file" "sed -I .bak 's/a/b/' src/a.ts" block
stopcase "sed -i inside a quoted command substitution" "echo \"\$(sed -i '' 's/a/b/' src/a.ts)\"" block
stopcase "sed -i through eval" "eval \"sed -i '' 's/a/b/' src/a.ts\"" block
stopcase "sed -i inside bash -l -c" "bash -l -c \"sed -i '' 's/a/b/' src/a.ts\"" block
stopcase "sed -i in sh -c on a positional argument" "bash -c 'sed -i \"\" \"s/a/b/\" \"\$1\"' _ src/a.ts" block
stopcase "find -exec sh -c sed -i over code files" "find src -name '*.ts' -exec sh -c 'sed -i \"\" \"s/a/b/\" \"\$1\"' _ {} \\;" block
stopcase "sed -i with a command substitution in its script" "sed -i '' \"s#x#\$(python3 -c \"import os;print(1)\")#\" src/a.ts" block
stopcase "sed with -i after the script" "sed 's/a/b/' -i src/a.ts" block
stopcase "sed -i on a doc with a comment that has an apostrophe" "sed -i '' 's/a/b/' notes.md # don't touch src/a.ts" pass
stopcase "grep for sed -i in a code file" "grep -rn \"sed -i\" src/a.ts" pass
stopcase "grep -c for sed -i in a code file" "grep -c \"sed -i\" src/a.ts" pass
stopcase "sed -i on a doc with a balanced \$( ) in its script, then a read of a code file" "sed -i '' \"s/x/\$(date +%F)/\" notes.md && cat src/a.ts" pass
stopcase "sed -i inside zsh -c" "zsh -c 'sed -i \"\" \"s/a/b/\" src/a.ts'" block
stopcase "a commit message naming sed -i and a code file" "git commit -m \"fix sed -i on src/a.ts\"" pass
stopcase "a local commit alone" "git commit -m 'fix: x'" pass
stopcase "a code edit then a test run" "$(printf "echo x > src/a.ts; npx vitest run > out.log 2>&1")" pass
transcript() { # transcript <file> <row>...
  f=$1; shift; : > "$f"; for r in "$@"; do printf '%s\n' "$r" >> "$f"; done
}
stopon() { # stopon <label> <transcript> <session> <block|pass> [stop_hook_active]
  o=$(printf '{"session_id":"%s","hook_event_name":"Stop","stop_hook_active":%s,"transcript_path":"%s"}' "$3" "${5:-false}" "$2" | python3.14 "$HOOK")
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
o=$(printf '{"session_id":"t-s2","hook_event_name":"SubagentStop","stop_hook_active":false,"transcript_path":"%s","agent_transcript_path":"%s"}' "$tr" "$tr" | python3.14 "$HOOK")
[ -z "$o" ] && echo "ok   SubagentStop passes" || { echo "FAIL SubagentStop blocked"; fail=1; }
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$META" "$DONE"
stopon "a meta row does not end the turn" "$tr" t-w2 block
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$TEST" "$DONE"
stopon "a code edit with a test run passes" "$tr" t-w3 pass
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$TESTER" "$DONE"
stopon "a code edit with a tester subagent passes" "$tr" t-w4 pass
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$NOTE" "$DONE"
stopon "a notification starts a new turn" "$tr" t-w5 pass
SEP=$(python3.14 -c 'import json; print(json.dumps({"type":"user","message":{"role":"user","content":"line break"}}, ensure_ascii=False))')
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$DONE" "$SEP" "$DONE"
stopon "a raw U+2028 in a prompt does not open the previous turn" "$tr" t-w6 pass
rm -f "$tr"
clean
exit $fail
