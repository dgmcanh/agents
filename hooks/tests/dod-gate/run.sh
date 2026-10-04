#!/bin/sh
# Runs dod-gate.py on each case file and checks its exit code; prints FAIL lines and exits 1 on any.
cd "$(dirname "$0")" || exit 1
HOOK=${HOOK:-../../dod-gate.py}
STATE="${TMPDIR:-/tmp}/claude-dod-gate/t1.json"
rm -f "$STATE"
fail=0
check() { # check <case> <expected exit>
  python3 "$HOOK" < "$1.json" > /dev/null 2>&1; got=$?
  [ "$got" = "$2" ] && echo "ok   $1 exit $got" || { echo "FAIL $1 exit $got, expected $2"; fail=1; }
}
check commit 0; check docsdaily 0; check docsdate 0; check pr 2; check pr 0; check echo 0
check passnoev 2; check passev 0; check defectnofix 2; check jira 2
rm -f "$STATE"
err=$(printf '{"session_id":"t1","hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"git push origin b"}}' | python3 "$HOOK" 2>&1 >/dev/null); got=$?
printf '%s\n' "$err" | grep -qx "## A commit" && echo "ok   push shows the commit section" || { echo "FAIL push misses the commit section"; fail=1; }
stopcase() { # stopcase <label> <bash command> <block|pass>
  t=$(mktemp)
  printf '%s\n' '{"type":"user","message":{"role":"user","content":"look"}}' > "$t"
  python3 -c 'import json,sys; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":sys.argv[1]}}]}}))' "$2" >> "$t"
  printf '%s\n' '{"type":"assistant","message":{"content":[{"type":"text","text":"Done."}]}}' >> "$t"
  o=$(printf '{"hook_event_name":"Stop","stop_hook_active":false,"transcript_path":"%s"}' "$t" | python3 "$HOOK")
  case "$o" in *'"decision": "block"'*) got=block;; *) got=pass;; esac
  [ "$got" = "$3" ] && echo "ok   stop after $1: $got" || { echo "FAIL stop after $1: $got, expected $3"; fail=1; }
  rm -f "$t"
}
stopcase "python3 -c" "python3 -c 'print(1)'" pass
stopcase "a redirect to /dev/null" "ls x 2>/dev/null" pass
stopcase "a stdin script naming no code file" "$(printf "python3 - <<'EOF'\nprint(1)\nEOF")" pass
stopcase "a stdin script editing a code file" "$(printf "python3 - <<'EOF'\nopen('src/a.ts','w')\nEOF")" block
stopcase "a redirect into a doc" "echo x >> notes.md" pass
stopcase "a redirect into a code file" "echo x > src/a.ts" block
stopcase "a redirect into a scratch code file" "echo x > /private/tmp/scratchpad/a.sh" pass
stopcase "a code script run into a log" "bash run-9.sh > out.log 2>&1" pass
stopcase "tee into a code file" "echo x | tee -a src/a.ts" block
stopcase "sed -i on a code file" "sed -i '' 's/a/b/' src/a.ts" block
tr=$(mktemp)
printf '%s\n' '{"type":"user","message":{"role":"user","content":"fix the doc"}}' \
  '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Edit","input":{"file_path":"/x/a.md"}}]}}' \
  '{"type":"assistant","message":{"content":[{"type":"text","text":"The doc is fixed."}]}}' > "$tr"
out=$(printf '{"hook_event_name":"Stop","stop_hook_active":false,"transcript_path":"%s"}' "$tr" | python3 "$HOOK")
[ -z "$out" ] && echo "ok   stop after a doc edit lets the turn end" || { echo "FAIL stop after a doc edit blocked"; fail=1; }
rm -f "$tr"
tr=$(mktemp)
printf '%s\n' '{"type":"user","message":{"role":"user","content":"build it"}}' \
  '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Edit","input":{"file_path":"/x/a.rs"}}]}}' \
  '{"type":"assistant","message":{"content":[{"type":"text","text":"It is done and all tests pass."}]}}' > "$tr"
out=$(printf '{"hook_event_name":"Stop","stop_hook_active":false,"transcript_path":"%s"}' "$tr" | python3 "$HOOK")
case "$out" in *'"decision": "block"'*) echo "ok   stop blocks a done claim after work";; *) echo "FAIL stop did not block"; fail=1;; esac
out=$(printf '{"hook_event_name":"Stop","stop_hook_active":true,"transcript_path":"%s"}' "$tr" | python3 "$HOOK")
[ -z "$out" ] && echo "ok   stop lets the second stop through" || { echo "FAIL stop blocked twice"; fail=1; }
out=$(printf '{"hook_event_name":"SubagentStop","stop_hook_active":false,"transcript_path":"/nonexistent","agent_transcript_path":"%s"}' "$tr" | python3 "$HOOK")
case "$out" in *'"decision": "block"'*) echo "ok   a subagent's done claim after work is sent back";; *) echo "FAIL subagent stop did not block"; fail=1;; esac
rm -f "$tr" "$STATE"
exit $fail
