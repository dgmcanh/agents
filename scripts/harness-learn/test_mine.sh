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
{"type":"attachment","attachment":{"type":"skill_listing","content":"- alpha: Does alpha things.\n- beta\n- plug:gamma: Gamma things.\n- apps/web:deploy: Deploys.\n- ship-local (ship): Ships."}}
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
has 'skill listing [0-9]+ chars, 5 entries$' "listing counts the entries, a directory-scoped name and a name with an alias too"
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
sleep 1; printf '%s\n' '{"type":"attachment","entrypoint":"sdk-cli","attachment":{"type":"skill_listing","content":"- probe: P."}}' '{"type":"assistant","entrypoint":"sdk-cli","message":{"id":"p1","model":"claude-opus-5-5","usage":{"input_tokens":10,"cache_creation_input_tokens":0,"cache_read_input_tokens":0,"output_tokens":5},"content":[{"type":"text","text":"OK"}]}}' > "$P2/g.jsonl"
OUT=$(cd "$WS2" && HOME=$T/home CLAUDE_CODE_SESSION_ID=d "$PY" "$M" setup 10)
has '^sessions: 1, requests: 4, compactions: 1$' "a headless claude -p session is not mined"
OUT=$(cd "$WS2" && HOME=$T/home CLAUDE_CODE_SESSION_ID=d "$PY" "$M" listing 1)
has 'skill listing [0-9]+ chars, 1 entries$' "listing still reads a headless probe session"
rm "$P2/g.jsonl"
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
R5=$T/r5; WS5=$R5/ws; mkdir -p "$WS5/.claude/skills/own/scripts/deep" "$WS5/.claude/skills/draft-x" "$WS5/.claude/skills/slashed/scripts" "$WS5/.claude/skills/subbed" "$WS5/.claude/agents" "$WS5/.claude/hooks" "$WS5/.claude/docs" "$WS5/.claude/rules" "$WS5/.claude/commands" "$R5/shared/idle"
P5=$T/home/.claude/projects/$(cd "$WS5" && pwd -P | sed 's#[/.]#-#g'); mkdir -p "$P5/a/subagents"
printf -- '---\nname: own\ndescription: "Opens a pull request. Load it when asked."\n---\nbody\n' > "$WS5/.claude/skills/own/SKILL.md"
printf -- '---\nname: idle\ndescription: Parks a topic.\n---\n' > "$R5/shared/idle/SKILL.md" && ln -s ../../../shared/idle "$WS5/.claude/skills/idle"
printf -- '---\nname: slashed\ndescription: Runs by its command.\n---\n' > "$WS5/.claude/skills/draft-x/SKILL.md"
cp "$WS5/.claude/skills/draft-x/SKILL.md" "$WS5/.claude/skills/slashed/SKILL.md"
printf -- '---\nname: subbed\ndescription: Loads in a subagent.\n---\n' > "$WS5/.claude/skills/subbed/SKILL.md"
mkdir "$WS5/.claude/skills/byhand" && printf -- '---\nname: byhand\ndescription: Starts by hand.\ndisable-model-invocation: true\n---\n' > "$WS5/.claude/skills/byhand/SKILL.md"
printf -- '---\ndescription: Shows the stats.\n---\n' > "$WS5/.claude/commands/stats.md"
printf -- '---\ndescription: Typed only.\ndisable-model-invocation: true\n---\n' > "$WS5/.claude/commands/typed.md"
printf '"""Checks the assignee."""\nimport helper\n' > "$WS5/.claude/skills/own/scripts/assign.py"; printf '# never run\n' > "$WS5/.claude/skills/own/scripts/dusty.sh"
printf '"""Shared by assign."""\nimport base\n' > "$WS5/.claude/skills/own/scripts/helper.py"; printf '"""Under helper."""\n' > "$WS5/.claude/skills/own/scripts/base.py"
printf '# after a newline\n' > "$WS5/.claude/skills/own/scripts/newline.sh"; printf '# through a variable\n' > "$WS5/.claude/skills/own/scripts/viavar.sh"; printf '# beside another\n' > "$WS5/.claude/skills/own/scripts/bydir.sh"; printf '// drives a page\n' > "$WS5/.claude/skills/own/scripts/deep/inner.mjs"
printf '"""A twin nobody runs."""\n' > "$WS5/.claude/skills/slashed/scripts/assign.py"; printf '# caps the targets\n' > "$WS5/.claude/skills/own/scripts/wired.sh"
printf -- '---\nname: tester\ndescription: Proves a change.\n---\n' > "$WS5/.claude/agents/tester.md"
printf '"""Refuses a merge."""\n' > "$WS5/.claude/hooks/guard.py"; printf '"""States a rule."""\n' > "$WS5/.claude/hooks/quiet.py"
printf '"""Answers in JSON."""\nprint("Refused once: this is a doc edit and no skill")\n' > "$WS5/.claude/hooks/json.py"; printf '"""Asks the person."""\n' > "$WS5/.claude/hooks/asks.py"; printf '"""Names a key."""\nreason = f"No board item holds {key} at in progress"\n' > "$WS5/.claude/hooks/keyed.py"
printf '{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"command":"python3 \\"$CLAUDE_PROJECT_DIR/.claude/hooks/guard.py\\""},{"command":"python3 .claude/hooks/quiet.py"},{"command":"python3 .claude/hooks/json.py"},{"command":"python3 ${CLAUDE_PROJECT_DIR}/.claude/hooks/asks.py"},{"command":"python3 .claude/hooks/keyed.py"}]}],"SessionStart":[{"hooks":[{"command":"sh .claude/skills/own/scripts/wired.sh"}]}]}}' > "$WS5/.claude/settings.json"
printf '# Runbook\n' > "$WS5/.claude/docs/read.md"; printf '# After a cd\n' > "$WS5/.claude/docs/cded.md"; printf '# Old\n' > "$WS5/.claude/docs/unread.md"; printf '# Scoped\n' > "$WS5/.claude/rules/scoped.md"
cat > "$P5/a.jsonl" <<'EOF'
{"type":"attachment","attachment":{"type":"deferred_tools_delta","addedNames":["Monitor","mcp__jira__get","mcp__jira__search","mcp__timer__report"]}}
{"type":"user","message":{"role":"user","content":"<command-name>/slashed</command-name>"}}
{"type":"assistant","message":{"id":"m1","content":[{"type":"tool_use","id":"t1","name":"Skill","input":{"skill":"plug:own"}},{"type":"tool_use","id":"t2","name":"Agent","input":{"subagent_type":"tester","prompt":"p"}},{"type":"tool_use","id":"t3","name":"Bash","input":{"command":"uv run \"${CLAUDE_PROJECT_DIR:-$HOME/gone}\"/.claude/skills/own/scripts/assign.py 4"}},{"type":"tool_use","id":"t4","name":"Read","input":{"file_path":".claude/docs/read.md"}},{"type":"tool_use","id":"t7","name":"Read","input":{"file_path":"/elsewhere/docs/unread.md"}},{"type":"tool_use","id":"t8","name":"Bash","input":{"command":"echo evidence\n.claude/skills/own/scripts/newline.sh; cd .claude && wc -l docs/cded.md"}},{"type":"tool_use","id":"t9","name":"Bash","input":{"command":"cd /elsewhere && cat docs/unread.md .claude/skills/own/scripts/dusty.sh; P=\"$CLAUDE_PROJECT_DIR\"/.claude/skills/own/scripts; sh $P/viavar.sh; sh \"$(dirname \"$P/viavar.sh\")\"/bydir.sh"}},{"type":"tool_use","id":"t5","name":"mcp__jira__get","input":{}}]}}
{"type":"attachment","attachment":{"type":"hook_blocking_error","hookEvent":"PreToolUse","blockingError":{"blockingError":"notes.py: refused","command":"python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/guard.py\""}}}
{"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t4","is_error":true,"content":"PreToolUse:Write hook error: Refused once: this is a doc edit and no skill"}]}}
{"type":"attachment","attachment":{"type":"hook_success","hookEvent":"PreToolUse","stdout":"{\"permissionDecision\": \"ask\"}","command":"[ ! -f x ] || python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/asks.py\""}}
{"type":"attachment","attachment":{"type":"hook_success","hookEvent":"PreToolUse","stdout":"","command":"python3 .claude/hooks/quiet.py"}}
{"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t7","is_error":true,"content":"PreToolUse:Edit hook error: No board item holds DPT-12 at in progress"}]}}
{"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"t8","content":"<command-name>/idle</command-name> PreToolUse:Bash hook error: [python3 .claude/hooks/quiet.py]: quoted"}]}}
EOF
printf '{"type":"attachment","attachment":{"type":"nested_memory","path":"%s/.claude/rules/scoped.md"}}\n' "$WS5" >> "$P5/a.jsonl"
printf '%s\n' '{"type":"assistant","message":{"id":"s1","content":[{"type":"tool_use","id":"s1","name":"Skill","input":{"skill":"subbed"}}]}}' > "$P5/a/subagents/agent-x.jsonl"
sleep 1; printf '%s\n' '{"type":"assistant","message":{"id":"m2","content":[{"type":"tool_use","id":"t6","name":"Bash","input":{"command":"ls"}}]}}' > "$P5/b.jsonl"
sleep 1; user "this session" > "$P5/c.jsonl"
OUT=$(cd "$WS5" && HOME=$T/home "$PY" "$M" parts 10)
has '^skill +own +5 lines +used +1/2 .*Opens a pull request\.$' "parts counts a skill loaded under a plugin prefix and prints its first sentence"
has '^skill +slashed .*used +1/2 ' "parts counts a skill started by its slash command"
has '^skill +idle +4 lines +used +0/2 +last +never' "parts lists a symlinked skill no session loaded, a result that quotes its command aside"
has '^skill +subbed .*used +1/2 ' "parts counts a skill only a subagent loaded"
has '^skill +stats .*used +0/2 .*Shows the stats\.$' "parts lists a command file"
has '^skill +byhand .*used +0/2 .* user-invoked: Starts by hand\.$' "parts marks a skill only the user can start"
has '^skill +typed .*used +0/2 .* user-invoked: Typed only\.$' "parts marks a command file only the user can start"
has '^agent +tester .*used +1/2 ' "parts counts a role card by the spawns that name it"
has '^hook +guard\.py .*used +1/2 .*Refuses a merge\.$' "parts counts a hook by the sessions it refused in"
has '^hook +quiet\.py .*used +0/2 ' "parts lists a wired hook that ran in silence as not used, a result that quotes its refusal aside"
has '^hook +json\.py .*used +1/2 ' "parts counts a hook that refused in JSON by the words its source holds"
has '^hook +asks\.py .*used +1/2 ' "parts counts a hook that asked, wired with a braced variable"
has '^hook +keyed\.py .*used +1/2 ' "parts counts a hook that refused in JSON with words its source builds around a value"
has '^hook +wired\.sh .*used +0/2 ' "parts lists a wired script under a skill as a hook"
has '^script +own/assign\.py .*used +1/2 .*Checks the assignee\.$' "parts counts a script a command named behind a shell default"
has '^script +slashed/assign\.py .*used +0/2 ' "parts keeps a script of the same name in another skill at no use"
has '^script +own/helper\.py .*used +1/2 ' "parts counts a module through the script that imports it"
has '^script +own/base\.py .*used +1/2 ' "parts follows an import through a second module"
has '^script +own/newline\.sh .*used +1/2 ' "parts reads a script named at the start of a line"
has '^script +own/viavar\.sh .*used +1/2 ' "parts reads a script run through a variable the command sets"
has '^script +own/bydir\.sh .*used +1/2 ' "parts reads a script run beside another through dirname"
has '^script +own/dusty\.sh .*used +0/2 ' "parts lists a script no command named"
has '^script +own/inner\.mjs .*used +0/2 ' "parts lists a script in a nested folder"
has '^doc +docs/read\.md .*used +1/2 ' "parts counts a doc a tool call read"
has '^doc +docs/cded\.md .*used +1/2 ' "parts reads a doc named after a cd in the same command"
has '^doc +docs/unread\.md .*used +0/2 ' "parts leaves a doc at no use when a call names the same tail in another tree or from another folder"
has '^doc +rules/scoped\.md .*used +1/2 ' "parts counts a path rule by its load"
has '^mcp +jira +2 tools +used +1/2 ' "parts counts an MCP server by the sessions that called it"
has '^mcp +timer +1 tools +used +0/2 ' "parts lists a loaded MCP server no session called"
N=$(printf '%s\n' "$OUT" | grep -Ev '^(mcp|#)' | grep -Ec 'used +0/2')
has "^[0-9]+ parts of our own, .* $N with no use in 2 sessions; 2 MCP servers, 1 with no call\$" "parts totals its own parts apart from the MCP servers"
OUT=$(cd "$WS5" && HOME=$T/home "$PY" "$M" parts 10 | grep -E 'draft-x|Monitor|^script +own/wired|^skill +(idle|own) .*user-invoked')
[ -z "$OUT" ] && echo "ok   parts leaves out a draft folder and a built-in tool, and lists a wired script once" || { echo "FAIL parts listed what it should not: $OUT"; fail=1; }
OUT=$(cd "$WS5" && HOME=$T/home "$PY" "$M" gates 10)
has '^PreToolUse:guard\.py +1 refusals' "gates reads the hook from the command when the message names another file"
rm -rf "$T"; exit $fail
