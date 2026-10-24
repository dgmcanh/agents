#!/bin/sh
# Runs `mine.py` confidence, setup, listing, triggers, gates and hits over scratch transcripts; FAIL lines and exit 1 on any.
M=$(cd "$(dirname "$0")" && pwd)/mine.py
T=$(mktemp -d); WS=$T/ws; mkdir -p "$WS"
PY=$(uv python find)
SLUG=$(cd "$WS" && pwd -P | sed 's#[/.]#-#g'); P=$T/home/.claude/projects/$SLUG; mkdir -p "$P"
fail=0
unset CLAUDE_CODE_SESSION_ID
has() { if printf '%s\n' "$OUT" | grep -Eq "$1"; then echo "ok   $2"; else echo "FAIL $2: no line matching '$1'"; fail=1; fi; }
user() { "$PY" -c 'import json,sys; print(json.dumps({"type":"user","message":{"role":"user","content":sys.argv[1]}}))' "$1"; }
say() { "$PY" -c 'import json,sys; print(json.dumps({"type":"assistant","message":{"content":[{"type":"text","text":sys.argv[1]}]}}))' "$1"; }
{
  user "q1"; say "Answer.
**Confidence:** 90 — ran it"; user "thanks, next"
  say "Answer 2.
**Confidence:** 60 — from memory"; user "that's wrong, it uses Rush"
  say "Answer 3.
**Confidence:** 95 — ran it"; user "<task-notification>done</task-notification>"; say "Status."; user "go on"
  say "Answer 4, no line."; user "ok"
  say "Findings:
- **Confidence:** 95 — first finding
**Confidence:** 55 — the lowest"; user "No, go ahead and post them"
  say "Quote:
\`\`\`
**Confidence:** 99 — quoted
\`\`\`
**Confidence:** 70 — read part"; user "that’s not it"
  say "**Confidence:** 9/10 — out of ten"; user "fine"
  say "Answer 5.
**Confidence:** 80 — read it"
} > "$P/a.jsonl"
sleep 1; user "this session" > "$P/b.jsonl"
OUT=$(cd "$WS" && HOME=$T/home "$PY" "$M" confidence 10)
has '^scored replies: 5 ' "only replies with a score and a next prompt count"
has '^50-69 +2 +58 +50%$' "the last line of a reply is its score, and a go-ahead is not a miss"
has '^70-84 +1 +70 +0%$' "a line in a code fence does not count, and a curly apostrophe still marks a miss"
has '^85-94 +1 +90 +100%$' "a reply followed by a plain prompt is kept"
has '^95-100 +1 +95 +100%$' "a notification between reply and prompt does not end the pair"
has '^Brier 0\.213, constant guess at the kept rate 0\.240$' "the Brier score and its baseline"
has "that's wrong, it uses Rush" "the correction is printed for review"
if printf '%s\n' "$OUT" | grep -q 'No, go ahead'; then echo "FAIL a go-ahead is printed as a correction"; fail=1; else echo "ok   a go-ahead is not printed as a correction"; fi
WS2=$T/ws2; mkdir -p "$WS2"
P2=$T/home/.claude/projects/$(cd "$WS2" && pwd -P | sed 's#[/.]#-#g'); mkdir -p "$P2"
U0='{"input_tokens":0,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":0}'
cat > "$P2/c.jsonl" <<EOF
{"type":"attachment","attachment":{"type":"skill_listing","content":"- alpha: Does alpha things.\n- beta\n- plug:gamma: Gamma things.\n- apps/web:deploy: Deploys."}}
{"type":"attachment","attachment":{"type":"instructions","files":[{"path":"/x/CLAUDE.md","content":"abc"},{"path":"/x/agents/rules.md","content":"abcdef"}]}}
{"type":"api-request","params":{"output_config":{"effort":"high"}}}
{"type":"assistant","message":{"id":"m1","model":"claude-opus-5-5","usage":{"input_tokens":10,"cache_creation_input_tokens":50000,"cache_read_input_tokens":0,"output_tokens":5},"content":[{"type":"tool_use","id":"t1","name":"Bash","input":{"command":"git push origin b"}}]}}
{"type":"assistant","message":{"id":"m1","model":"claude-opus-5-5","usage":{"input_tokens":10,"cache_creation_input_tokens":60000,"cache_read_input_tokens":0,"output_tokens":5},"content":[{"type":"text","text":"streamed tail"}]}}
{"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t1","content":"PreToolUse:Bash hook error: [python3 \"\$CLAUDE_PROJECT_DIR/../agents/hooks/dod-gate.py\"]: Definition of Done"}]}}
{"type":"api-request","params":{"output_config":{"effort":"max"}}}
{"type":"assistant","message":{"id":"m2","model":"claude-opus-5-5","usage":{"input_tokens":10,"cache_creation_input_tokens":0,"cache_read_input_tokens":250000,"output_tokens":5},"content":[{"type":"tool_use","id":"t2","name":"Bash","input":{"command":"git push origin b"}}]}}
{"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t2","content":"ok"}]}}
{"type":"attachment","attachment":{"type":"hook_additional_context","hookEvent":"UserPromptSubmit","content":["CAVEMAN"]}}
{"type":"user","message":{"role":"user","content":"<command-name>/pr-create</command-name>"}}
{"type":"assistant","message":{"id":"m3","model":"claude-opus-5-5","usage":$U0,"content":[{"type":"tool_use","id":"t3","name":"Bash","input":{"command":"gh pr create --title t"}}]}}
{"type":"assistant","message":{"id":"m4","model":"claude-opus-5-5","usage":$U0,"content":[{"type":"tool_use","id":"t4","name":"Edit","input":{"file_path":"/x/docs/a.md"}}]}}
{"type":"attachment","attachment":{"type":"hook_blocking_error","hookEvent":"Stop","blockingError":{"blockingError":"End the reply with the confidence line","command":"python3 \"\$CLAUDE_PROJECT_DIR/../agents/hooks/confidence-gate.py\""}}}
{"type":"system","subtype":"compact_boundary"}
EOF
sleep 1; user "this session" > "$P2/d.jsonl"
OUT=$(cd "$WS2" && HOME=$T/home "$PY" "$M" setup 10)
has '^sessions: 1, requests: 4, compactions: 1$' "setup counts each request once and the compactions"
has '^first request: median 60010 tokens' "setup reads the final usage of the first request"
has '^peak context: median 250010 tokens' "setup reads the peak context"
has '^effort, share of cost: high 75%, max 25%$' "an effort carries to the requests after its api-request"
has '^UserPromptSubmit text: 1 injections, median 7 chars' "setup counts the text a hook adds to every prompt"
OUT=$(cd "$WS2" && HOME=$T/home "$PY" "$M" listing 10)
has 'skill listing [0-9]+ chars, 4 entries$' "listing counts the entries, a directory-scoped name too"
has '^name only: beta$' "listing names a skill that lost its description"
has '/x/agents/rules.md \(6 chars\)' "listing names each loaded instruction file"
sleep 1; printf '%s\n' '{"type":"attachment","attachment":{"type":"skill_listing","content":"- delta: D."}}' > "$P2/e.jsonl"
OUT=$(cd "$WS2" && HOME=$T/home CLAUDE_CODE_SESSION_ID=elsewhere "$PY" "$M" listing 1)
has 'skill listing [0-9]+ chars, 1 entries$' "a session run from another folder reads the newest transcript here, a probe's"
OUT=$(cd "$WS2" && HOME=$T/home CLAUDE_CODE_SESSION_ID=e "$PY" "$M" listing 1)
has '^no session with a skill listing$' "the transcript of the running session is skipped by its id"
rm "$P2/e.jsonl"
OUT=$(cd "$WS2" && HOME=$T/home "$PY" "$M" triggers 10 'pr-create=gh pr create' 'writing=/docs/')
has '^pr-create: loaded first in 1 of 1 sessions$' "a slash command counts as the skill loaded"
has '^writing: loaded first in 0 of 1 sessions$' "an action with no load before it is a miss"
OUT=$(cd "$WS2" && HOME=$T/home "$PY" "$M" gates 10)
has '^PreToolUse:dod-gate.py +1 refusals, next call the refused call unchanged 1$' "gates sees a repeat of the refused call"
has '^Stop:confidence-gate.py +1 refusals$' "gates counts a Stop send-back"
has '^refusals per 100 requests, by context at the time: <=100k 100\.0, <=400k 33\.3$' "gates puts each refusal in the bucket of the context before it"
WS3=$T/ws3; mkdir -p "$WS3"
P3=$T/home/.claude/projects/$(cd "$WS3" && pwd -P | sed 's#[/.]#-#g'); mkdir -p "$P3"
cat > "$P3/f.jsonl" <<'EOF'
{"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t1","is_error":true,"content":"PreToolUse:Bash hook error: refused"}]}}
{"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t2","content":"hits.txt: PreToolUse:Bash hook error: refused"}]}}
{"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t3","content":"[warn] Code style issues found in the above file."}]}}
EOF
sleep 1; user "this session" > "$P3/g.jsonl"
OUT=$(cd "$WS3" && HOME=$T/home "$PY" "$M" hits 10)
has '^hook refusal: 1 hits in 1 sessions$' "hits counts an error result, not a refusal quoted back"
has '^prettier: 1 hits in 1 sessions$' "hits reads a check printed by a command that exits 0"
rm -rf "$T"; exit $fail
