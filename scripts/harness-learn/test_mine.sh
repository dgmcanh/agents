#!/bin/sh
# Runs `mine.py` setup, listing, triggers, gates and hits over scratch transcripts; FAIL lines and exit 1 on any.
M=$(cd "$(dirname "$0")" && pwd)/mine.py
T=$(mktemp -d); WS=$T/ws; mkdir -p "$WS"
PY=$(uv python find)
SLUG=$(cd "$WS" && pwd -P | sed 's#[/.]#-#g'); P=$T/home/.claude/projects/$SLUG; mkdir -p "$P"
fail=0
unset CLAUDE_CODE_SESSION_ID
has() { if printf '%s\n' "$OUT" | grep -Eq "$1"; then echo "ok   $2"; else echo "FAIL $2: no line matching '$1'"; fail=1; fi; }
user() { "$PY" -c 'import json,sys; print(json.dumps({"type":"user","message":{"role":"user","content":sys.argv[1]}}))' "$1"; }
say() { "$PY" -c 'import json,sys; print(json.dumps({"type":"assistant","message":{"content":[{"type":"text","text":sys.argv[1]}]}}))' "$1"; }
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
{"type":"attachment","attachment":{"type":"hook_blocking_error","hookEvent":"Stop","blockingError":{"blockingError":"This turn edited code, ran no check and reports done","command":"python3 \"\$CLAUDE_PROJECT_DIR/../agents/hooks/dod-gate.py\""}}}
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
mkdir -p "$T/home/.claude-shared" && ln -s "$T/home/.claude/projects" "$T/home/.claude-shared/projects"
OUT=$(cd "$WS2" && HOME=$T/home CLAUDE_CONFIG_DIR= "$PY" "$M" setup 10)
has '^sessions: 1, requests: 4, compactions: 1$' "a projects folder two accounts share counts each session once"
rm "$T/home/.claude-shared/projects"
W2=$T/home/.claude-work/projects/$(cd "$WS2" && pwd -P | sed 's#[/.]#-#g'); mkdir -p "$W2"
sleep 1; printf '%s\n' '{"type":"attachment","attachment":{"type":"skill_listing","content":"- omega: O."}}' > "$W2/f.jsonl"
OUT=$(cd "$WS2" && HOME=$T/home CLAUDE_CONFIG_DIR= CLAUDE_CODE_SESSION_ID=elsewhere "$PY" "$M" listing 1)
has 'skill listing [0-9]+ chars, 1 entries$' "listing reads a session of another account, in ~/.claude-<account>"
rm -r "$T/home/.claude-work"
OUT=$(cd "$WS2" && HOME=$T/home "$PY" "$M" triggers 10 'pr-create=gh pr create' 'writing=/docs/')
has '^pr-create: loaded first in 1 of 1 sessions$' "a slash command counts as the skill loaded"
has '^writing: loaded first in 0 of 1 sessions$' "an action with no load before it is a miss"
OUT=$(cd "$WS2" && HOME=$T/home "$PY" "$M" gates 10)
has '^PreToolUse:dod-gate.py +1 refusals, next call the refused call unchanged 1$' "gates sees a repeat of the refused call"
has '^Stop:dod-gate.py +1 refusals$' "gates counts a Stop send-back"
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
R=$T/r; WS4=$R/ws; mkdir -p "$WS4/.claude/docs" "$WS4/.claude/skills/s" "$R/agents"
P4=$T/home/.claude/projects/$(cd "$WS4" && pwd -P | sed 's#[/.]#-#g'); mkdir -p "$P4/memory"
printf '# Rules\n\n- **Never push a branch the user owns**, since the user reviews every push to that remote first.\n- Prefer red tea over green coffee in the morning meeting kitchen today.\n' > "$R/agents/rules.md"
printf '# W\n\n@../agents/rules.md\n\n- Do not push a branch that the user owns; the user reviews every push to that remote.\n' > "$WS4/CLAUDE.md"
printf -- '---\nname: s\n---\n- Run the formatter over every changed file before the commit lands on main.\n- Run the formatter on each changed file before the commit lands on main branch.\n' > "$WS4/.claude/skills/s/SKILL.md"
printf '# Doc\n\n- Lint the database schema migrations with sqlfluff before deploying the stack.\n\n```\n- Never push a branch the user owns, since the user reviews every push to that remote first.\n```\n' > "$WS4/.claude/docs/x.md"
ln -s ../../../agents/rules.md "$WS4/.claude/docs/rules-link.md"
mkdir -p "$WS4/.claude/docs/tool/technical-specs" && printf '# Tool\n' > "$WS4/.claude/docs/tool/README.md"
printf -- '- Run the formatter over every changed file before the commit lands on main.\n' > "$WS4/.claude/docs/tool/technical-specs/spec.md"
printf -- '---\nname: m\n---\nLint the database schema migrations with sqlfluff before you deploy the stack.\n' > "$P4/memory/lint.md"
printf -- '- [Lint](lint.md) — lint the database schema migrations with sqlfluff before deploying\n' > "$P4/memory/MEMORY.md"
OUT=$(cd "$WS4" && HOME=$T/home "$PY" "$M" rules)
has 'CLAUDE\.md:5 .*agents/rules\.md:3|agents/rules\.md:3 .*CLAUDE\.md:5' "rules pairs a rule restated in an imported rules file"
has 'SKILL\.md:4 .*SKILL\.md:5' "rules pairs a rule said twice in one skill"
has 'x\.md:3 .*lint\.md:4|lint\.md:4 .*x\.md:3' "rules reads the memory files"
mkdir -p "$WS4/sub" && printf 'See @sub/b.md for more.\n' >> "$WS4/CLAUDE.md" && printf '@d.md\n' > "$WS4/sub/b.md"
printf -- '- Rotate the staging database password every quarter through the vault runbook.\n' > "$WS4/sub/d.md"
printf -- '- Rotate the staging database password each quarter through the vault runbook steps.\n\xe9\xff\n' > "$WS4/.claude/docs/latin.md"
printf -- '- secret\n' > "$WS4/.claude/docs/locked.md" && chmod 000 "$WS4/.claude/docs/locked.md"
OUT=$(cd "$WS4" && HOME=$T/home "$PY" "$M" rules 2>&1)
has 'sub/d\.md:1 .*latin\.md:1|latin\.md:1 .*sub/d\.md:1' "rules follows an import in prose and an import inside an import, and reads a file that is not UTF-8"
OUT=$(cd "$WS4" && HOME=$T/home "$PY" "$M" rules | grep -E 'tea|rules-link|x\.md:6|MEMORY|rules\.md:3 .*rules\.md:3|spec\.md')
[ -z "$OUT" ] && echo "ok   rules leaves out an unrelated rule, a fenced line, the memory index, a file reached twice and a topic's product docs" || { echo "FAIL rules paired what it should not: $OUT"; fail=1; }
rm -rf "$T"; exit $fail
