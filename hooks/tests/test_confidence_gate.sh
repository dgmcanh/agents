#!/bin/sh
# Feeds the confidence gate Stop events over scratch transcripts; FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/.." && pwd); G=$H/confidence-gate.py
T=$(mktemp -d); fail=0; n=0
export TMPDIR=$T
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
PROMPT='{"type":"user","uuid":"p1","message":{"role":"user","content":"check it"}}'
CALL='{"type":"assistant","message":{"content":[{"type":"tool_use","id":"t1","name":"Bash","input":{"command":"ls"}}]}}'
RESULT='{"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t1","content":"ok"}]}}'
META='{"type":"user","isMeta":true,"message":{"role":"user","content":"Stop hook feedback: add the line"}}'
say() { python3.14 -c 'import json,sys; print(json.dumps({"type":"assistant","message":{"content":[{"type":"text","text":sys.argv[1]}]}}))' "$1"; }
# stopas <session> <event> <active> <row>... prints block or pass; each call runs in a subshell, so files come from mktemp
stopas() {
  s=$1; ev=$2; active=$3; shift 3; f=$(mktemp "$T/t.XXXXXX")
  for r in "$@"; do printf '%s\n' "$r" >> "$f"; done
  o=$(printf '{"session_id":"%s","hook_event_name":"%s","stop_hook_active":%s,"transcript_path":"%s"}' "$s" "$ev" "$active" "$f" | python3.14 "$G")
  case "$o" in *'"decision": "block"'*) echo block;; *) echo pass;; esac
}
# stop <event> <active> <row>... in a session of its own
stop() { stopas "$(basename "$(mktemp "$T/s.XXXXXX")")" "$@"; }
ok "$(stop Stop false "$PROMPT" "$CALL" "$RESULT" "$(say 'Done.

**Confidence:** 90 — ran the tests')")" pass "a bold line with a score and a check passes"
ok "$(stop Stop false "$PROMPT" "$CALL" "$RESULT" "$(say 'Done.')")" block "a reply with no line is sent back"
ok "$(stop Stop false "$PROMPT" "$(say 'Yes.
Confidence: 95 - read the code')")" pass "a plain line passes"
ok "$(stop Stop false "$PROMPT" "$(say '**Confidence**: 90 — read all of it')")" pass "a bold label with the colon outside passes"
ok "$(stop Stop false "$PROMPT" "$(say '**Confidence:** 84 — read part of it')")" block "a score under 85 is sent back"
ok "$(stop Stop false "$PROMPT" "$(say 'Old replies:
- **Confidence:** 60 — from memory

**Confidence:** 90 — ran it')")" pass "the last line decides the score"
ok "$(stopas low Stop false "$PROMPT" "$(say '**Confidence:** 70 — read the code')")" block "the first stop of a turn under 85 is sent back"
ok "$(stopas low Stop true "$PROMPT" "$(say '**Confidence:** 70 — read the code')" "$META" "$(say 'Blocked: no access to prod.
**Confidence:** 70 — read the code; prod is out of reach')")" pass "a turn under 85 is sent back once only"
ok "$(stop Stop false "$PROMPT" "$(say '- **Confidence:** **90** — ran it')")" pass "a bullet with a bold number passes"
ok "$(stop Stop false "$PROMPT" "$(say '**Confidence:** 90/100 — ran it')")" pass "a score out of 100 passes"
ok "$(stop Stop false "$PROMPT" "$(say '**Confidence:** 100% — ran it')")" pass "a percent sign passes"
ok "$(stop Stop false "$PROMPT" "$(say '**Confidence:** high')")" block "a line with no number is sent back"
ok "$(stop Stop false "$PROMPT" "$(say '**Confidence:** 90')")" block "a line naming no check is sent back"
ok "$(stop Stop false "$PROMPT" "$(say '**Confidence:** 9/10 — ran it')")" block "a score out of 10 is sent back"
ok "$(stop Stop false "$PROMPT" "$(say '**Confidence:** 0.9 — ran it')")" block "a fraction is sent back"
ok "$(stop Stop false "$PROMPT" "$(say '**Confidence:** 150 — sure')")" block "a score over 100 is sent back"
ok "$(stop Stop false "$PROMPT" "$(say 'my confidence: 90 — overall')")" block "the word inside a sentence is not the line"
ok "$(stop Stop false "$PROMPT" "$(say '**Confidence:** 90
- a bullet')")" block "a check on the next line does not count"
ok "$(stop Stop false "$PROMPT" "$(say '**Confidence:** 90 —
the check')")" block "a dash with the check on the next line does not count"
ok "$(stop Stop false "$PROMPT" "$(say 'Done.
**Confidence:** 90 — ran it')" "$META" "$(say 'Met the other hook reason.')")" block "a continuation that drops the line is checked on its own"
ok "$(stop Stop false "$PROMPT" "$(say 'The form:
```
**Confidence:** 90 — ran it
```')")" block "a line inside a code fence does not count"
ok "$(stop Stop false "$PROMPT" "$(say '**Confidence:** 80 — draft')" "$CALL" "$RESULT" "$(say 'Done.')")" block "a line before the last tool call does not count"
ok "$(stop Stop false "$PROMPT" "$CALL" "$RESULT" "$(say 'Done.')" "$(say '**Confidence:** 85 — read it')")" pass "a line in a later text row of the same reply passes"
ok "$(stop Stop false "$PROMPT" "$(say 'Done.')" "$META")" block "a meta row after the reply does not hide it"
SEP=$(python3.14 -c 'import json; print(json.dumps({"type":"user","uuid":"p2","message":{"role":"user","content":"line break"}}, ensure_ascii=False))')
ok "$(stop Stop false "$PROMPT" "$(say 'A.
**Confidence:** 90 — ran it')" "$SEP" "$(say 'Done.')")" block "a raw U+2028 in a prompt does not open the previous turn"
ok "$(stop Stop true "$PROMPT" "$(say 'Done.')" "$META" "$(say 'Fixed the other hook reason.')")" block "a continuation after another hook's block is still checked"
ok "$(stopas once Stop false "$PROMPT" "$(say 'Done.')")" block "the first stop of a turn with no line is sent back"
ok "$(stopas once Stop true "$PROMPT" "$(say 'Done.')" "$META" "$(say 'Still no line.')")" pass "the same turn is sent back once only"
NEXT='{"type":"user","uuid":"p3","message":{"role":"user","content":"next"}}'
ok "$(stopas once Stop false "$PROMPT" "$(say 'Done.')" "$META" "$(say 'Still no line.')" "$NEXT" "$(say 'Done again.')")" block "the next turn of that session is checked again"
# lag <last_assistant_message> <row>...: the transcript has not caught up with the final reply yet
lag() {
  f=$(mktemp "$T/t.XXXXXX"); m=$1; shift
  for r in "$@"; do printf '%s\n' "$r" >> "$f"; done
  o=$(python3.14 -c 'import json,sys; print(json.dumps({"session_id":sys.argv[1],"hook_event_name":"Stop","stop_hook_active":False,"transcript_path":sys.argv[2],"last_assistant_message":sys.argv[3]}))' "$(basename "$f")" "$f" "$m" | python3.14 "$G")
  case "$o" in *'"decision": "block"'*) echo block;; *) echo pass;; esac
}
ok "$(lag 'Done.' "$PROMPT" "$CALL" "$RESULT")" block "a reply the transcript has not caught up with is checked from the payload"
ok "$(lag 'Done.

**Confidence:** 90 — ran it' "$PROMPT" "$CALL" "$RESULT")" pass "a payload reply with the line passes"
ok "$(stop SubagentStop false "$PROMPT" "$(say 'Report.')")" pass "a subagent report is not gated"
ok "$(stop Stop false "$PROMPT" "$CALL" "$RESULT")" pass "a turn with no reply text passes"
o=$(printf '{"hook_event_name":"Stop","stop_hook_active":false,"transcript_path":"%s/none.jsonl"}' "$T" | python3.14 "$G"; echo "exit $?")
ok "$o" "exit 0" "a missing transcript fails open"
ok "$(echo 'not json' | python3.14 "$G" 2>/dev/null; echo $?)" 0 "bad input fails open"
f=$T/r.jsonl; printf '%s\n%s\n' "$PROMPT" "$(say 'Done.')" > "$f"
r=$(printf '{"session_id":"reason","hook_event_name":"Stop","stop_hook_active":false,"transcript_path":"%s"}' "$f" | python3.14 "$G")
case "$r" in *'**Confidence:** NN'*'docs/agents/confidence.md'*'answer line'*'under 85'*) ok 1 1 "the reason names the form, the doc, the repeated answer line and the bar";;
  *) ok "$r" "the form, the doc, the answer line, the bar" "the reason names the form, the doc, the repeated answer line and the bar";; esac
printf '%s\n%s\n' "$PROMPT" "$(say '**Confidence:** 70 — read the code')" > "$f"
r=$(printf '{"session_id":"lowreason","hook_event_name":"Stop","stop_hook_active":false,"transcript_path":"%s"}' "$f" | python3.14 "$G")
case "$r" in *'70, under 85'*'docs/agents/confidence.md'*'run the check'*'out of reach'*'blocker'*'never a blocker'*) ok 1 1 "the low-score reason names the score, the doc, the run, the blocker exit and its limit";;
  *) ok "$r" "the score, the doc, the run, the blocker, never a blocker" "the low-score reason names the score, the doc, the run, the blocker exit and its limit";; esac
BIG=$(python3.14 -c 'import json; print(json.dumps({"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t1","content":"x" * 4200000}]}}))')
P2='{"type":"user","uuid":"p2","message":{"role":"user","content":"next"}}'
LOW=$(say '**Confidence:** 70 — read the code')
ok "$(stopas big Stop false "$PROMPT" "$CALL" "$BIG" "$LOW")" block "a turn whose prompt is more than 4 MB back is sent back"
ok "$(stopas big Stop false "$PROMPT" "$CALL" "$BIG" "$LOW" "$P2" "$CALL" "$BIG" "$LOW")" block "the next such turn of that session is sent back too"
rm -rf "$T"; exit $fail
