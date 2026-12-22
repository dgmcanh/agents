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
has '^effort, share of cost: high 86%, max 14%$' "an effort carries to the requests after its api-request, a cache read at the model's own rate"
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
R5=$T/r5; WS5=$R5/ws; mkdir -p "$WS5/.claude/skills/own/scripts/deep" "$WS5/.claude/skills/slashed/scripts" "$WS5/.claude/skills/subbed" "$WS5/.claude/agents" "$WS5/.claude/hooks" "$WS5/.claude/docs" "$WS5/.claude/rules" "$WS5/.claude/commands" "$R5/shared/idle"
P5=$T/home/.claude/projects/$(cd "$WS5" && pwd -P | sed 's#[/.]#-#g'); mkdir -p "$P5/a/subagents"
printf -- '---\nname: own\ndescription: "Opens a pull request. Load it when asked."\n---\nbody\n' > "$WS5/.claude/skills/own/SKILL.md"
printf -- '---\nname: idle\ndescription: Parks a topic.\n---\n' > "$R5/shared/idle/SKILL.md" && ln -s ../../../shared/idle "$WS5/.claude/skills/idle"
printf -- '---\nname: slashed\ndescription: Runs by its command.\n---\n' > "$WS5/.claude/skills/slashed/SKILL.md"
printf -- '---\nname: subbed\ndescription: Loads in a subagent.\n---\n' > "$WS5/.claude/skills/subbed/SKILL.md"
mkdir "$WS5/.claude/skills/byhand" && printf -- '---\nname: byhand\ndescription: Starts by hand.\ndisable-model-invocation: true\n---\n' > "$WS5/.claude/skills/byhand/SKILL.md"
printf -- '---\ndescription: Shows the stats.\n---\n' > "$WS5/.claude/commands/stats.md"
printf -- '---\ndescription: Typed only.\ndisable-model-invocation: true\n---\n' > "$WS5/.claude/commands/typed.md"
printf '"""Checks the assignee."""\nimport helper\n' > "$WS5/.claude/skills/own/scripts/assign.py"; printf '# never run\n' > "$WS5/.claude/skills/own/scripts/dusty.sh"
printf '"""Shared by assign."""\nimport base\n' > "$WS5/.claude/skills/own/scripts/helper.py"; printf '"""Under helper."""\n' > "$WS5/.claude/skills/own/scripts/base.py"
printf '# after a newline\n' > "$WS5/.claude/skills/own/scripts/newline.sh"; printf '# through a variable\n' > "$WS5/.claude/skills/own/scripts/viavar.sh"; printf '# beside another\n' > "$WS5/.claude/skills/own/scripts/bydir.sh"; printf '// drives a page\n' > "$WS5/.claude/skills/own/scripts/deep/inner.mjs"; printf 'export const a = 1\n' > "$WS5/.claude/skills/own/scripts/typed.ts"
printf '"""A twin nobody runs."""\n' > "$WS5/.claude/skills/slashed/scripts/assign.py"; printf '# caps the targets\n' > "$WS5/.claude/skills/own/scripts/wired.sh"
printf -- '---\nname: tester\ndescription: Proves a change.\n---\n' > "$WS5/.claude/agents/tester.md"
printf '"""Refuses a merge."""\n' > "$WS5/.claude/hooks/guard.py"; printf '"""States a rule."""\n' > "$WS5/.claude/hooks/quiet.py"
printf '"""Answers in JSON."""\nprint("Refused once: this is a doc edit and no skill")\n' > "$WS5/.claude/hooks/json.py"; printf '"""Asks the person."""\n' > "$WS5/.claude/hooks/asks.py"; printf '"""Names a key."""\nreason = f"No board item holds {key} at in progress"\n' > "$WS5/.claude/hooks/keyed.py"
printf '{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"command":"python3 \\"$CLAUDE_PROJECT_DIR/.claude/hooks/guard.py\\""},{"command":"python3 .claude/hooks/quiet.py"},{"command":"python3 .claude/hooks/json.py"},{"command":"python3 ${CLAUDE_PROJECT_DIR}/.claude/hooks/asks.py"},{"command":"python3 .claude/hooks/keyed.py"}]}],"SessionStart":[{"hooks":[{"command":"sh .claude/skills/own/scripts/wired.sh"}]}]}}' > "$WS5/.claude/settings.json"
printf '# Runbook\n' > "$WS5/.claude/docs/read.md"; printf '# After a cd\n' > "$WS5/.claude/docs/cded.md"; printf '# Old\n' > "$WS5/.claude/docs/unread.md"; printf '# Scoped\n' > "$WS5/.claude/rules/scoped.md"
cat > "$P5/a.jsonl" <<'EOF'
{"type":"attachment","attachment":{"type":"deferred_tools_delta","addedNames":["Monitor","mcp__tracker__get","mcp__tracker__search","mcp__timer__report"]}}
{"type":"user","message":{"role":"user","content":"<command-name>/slashed</command-name>"}}
{"type":"assistant","message":{"id":"m1","content":[{"type":"tool_use","id":"t1","name":"Skill","input":{"skill":"plug:own"}},{"type":"tool_use","id":"t2","name":"Agent","input":{"subagent_type":"tester","prompt":"p"}},{"type":"tool_use","id":"t3","name":"Bash","input":{"command":"uv run \"${CLAUDE_PROJECT_DIR:-$HOME/gone}\"/.claude/skills/own/scripts/assign.py 4"}},{"type":"tool_use","id":"t4","name":"Read","input":{"file_path":".claude/docs/read.md"}},{"type":"tool_use","id":"t7","name":"Read","input":{"file_path":"/elsewhere/docs/unread.md"}},{"type":"tool_use","id":"t8","name":"Bash","input":{"command":"echo evidence\n.claude/skills/own/scripts/newline.sh; cd .claude && wc -l docs/cded.md"}},{"type":"tool_use","id":"t9","name":"Bash","input":{"command":"cd /elsewhere && cat docs/unread.md .claude/skills/own/scripts/dusty.sh; P=\"$CLAUDE_PROJECT_DIR\"/.claude/skills/own/scripts; sh $P/viavar.sh; sh \"$(dirname \"$P/viavar.sh\")\"/bydir.sh"}},{"type":"tool_use","id":"t5","name":"mcp__tracker__get","input":{}}]}}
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
mkdir -p "$T/bin5"; H5='{"surface":"hook","value":"PreToolUse Bash hooks/%s","script":"hooks/%s"}'
cat > "$T/bin5/handbook" <<EOF
#!/bin/sh
case "\$*" in
  "list --json") echo '[{"name":"w","on":true}]';;
  "--user list --json") echo '[]';;
  "show w --json") echo '{"dir":"$WS5/.claude","adds":[{"surface":"skill","value":"skills/own"},{"surface":"skill","value":"skills/idle"},{"surface":"skill","value":"skills/slashed"},{"surface":"skill","value":"skills/subbed"},{"surface":"skill","value":"skills/byhand"},{"surface":"slash_command","value":"commands/stats.md"},{"surface":"slash_command","value":"commands/typed.md"},{"surface":"agent","value":"agents/tester.md"},$(for h in guard quiet json asks keyed; do printf "$H5," $h.py $h.py; done){"surface":"hook","value":"SessionStart sh skills/own/scripts/wired.sh","script":"skills/own/scripts/wired.sh"},{"surface":"docs","value":"docs/read.md"},{"surface":"docs","value":"docs/cded.md"},{"surface":"docs","value":"docs/unread.md"},{"surface":"rule","value":"rules/scoped.md"}]}';;
  *) exit 2;;
esac
EOF
chmod +x "$T/bin5/handbook"
OUT=$(cd "$WS5" && HOME=$T/home PATH="$T/bin5:$PATH" "$PY" "$M" use 10)
has '^skill +own +5 lines +used +1/2 .*Opens a pull request\.$' "use counts a skill loaded under a plugin prefix and prints its first sentence"
has '^skill +slashed .*used +1/2 ' "use counts a skill started by its slash command"
has '^skill +idle +4 lines +used +0/2 +last +never' "use lists a symlinked skill no session loaded, a result that quotes its command aside"
has '^skill +subbed .*used +1/2 ' "use counts a skill only a subagent loaded"
has '^skill +stats .*used +0/2 .*Shows the stats\.$' "use lists a command file"
has '^skill +byhand .*used +0/2 .* user-invoked: Starts by hand\.$' "use marks a skill only the user can start"
has '^skill +typed .*used +0/2 .* user-invoked: Typed only\.$' "use marks a command file only the user can start"
has '^agent +tester .*used +1/2 ' "use counts a role card by the spawns that name it"
has '^hook +guard\.py .*used +1/2 .*Refuses a merge\.$' "use counts a hook by the sessions it refused in"
has '^hook +quiet\.py .*used +0/2 ' "use lists a wired hook that ran in silence as not used, a result that quotes its refusal aside"
has '^hook +json\.py .*used +1/2 ' "use counts a hook that refused in JSON by the words its source holds"
has '^hook +asks\.py .*used +1/2 ' "use counts a hook that asked, wired with a braced variable"
has '^hook +keyed\.py .*used +1/2 ' "use counts a hook that refused in JSON with words its source builds around a value"
has '^hook +wired\.sh .*used +0/2 ' "use lists a wired script under a skill as a hook"
has '^script +own/assign\.py .*used +1/2 .*Checks the assignee\.$' "use counts a script a command named behind a shell default"
has '^script +slashed/assign\.py .*used +0/2 ' "use keeps a script of the same name in another skill at no use"
has '^script +own/helper\.py .*used +1/2 ' "use counts a module through the script that imports it"
has '^script +own/base\.py .*used +1/2 ' "use follows an import through a second module"
has '^script +own/newline\.sh .*used +1/2 ' "use reads a script named at the start of a line"
has '^script +own/viavar\.sh .*used +1/2 ' "use reads a script run through a variable the command sets"
has '^script +own/bydir\.sh .*used +1/2 ' "use reads a script run beside another through dirname"
has '^script +own/dusty\.sh .*used +0/2 ' "use lists a script no command named"
has '^script +own/inner\.mjs .*used +0/2 ' "use lists a script in a nested folder"
if printf '%s\n' "$OUT" | grep -q 'typed\.ts'; then echo "FAIL use listed a TypeScript module the import count cannot credit"; fail=1; else echo "ok   use lists no TypeScript module"; fi
has '^doc +w/docs/read\.md .*used +1/2 ' "use counts a doc a tool call read"
has '^doc +w/docs/cded\.md .*used +1/2 ' "use reads a doc named after a cd in the same command"
has '^doc +w/docs/unread\.md .*used +0/2 ' "use leaves a doc at no use when a call names the same tail in another tree or from another folder"
has '^doc +w/rules/scoped\.md .*used +1/2 ' "use counts a path rule by its load"
has '^mcp +tracker +2 tools +used +1/2 ' "use counts an MCP server by the sessions that called it"
has '^mcp +timer +1 tools +used +0/2 ' "use lists a loaded MCP server no session called"
N=$(printf '%s\n' "$OUT" | grep -Ev '^(mcp|#)' | grep -Ec 'used +0/2')
has "^[0-9]+ parts of our own, .* $N with no use in 2 sessions; 2 MCP servers, 1 with no call\$" "use totals its own parts apart from the MCP servers"
OUT=$(cd "$WS5" && HOME=$T/home PATH="$T/bin5:$PATH" "$PY" "$M" use 10 | grep -E 'Monitor|^script +own/wired|^skill +(idle|own) .*user-invoked')
[ -z "$OUT" ] && echo "ok   use leaves out a built-in tool, and lists a wired script once" || { echo "FAIL use listed what it should not: $OUT"; fail=1; }
OUT=$(cd "$WS5" && HOME=$T/home "$PY" "$M" gates 10)
has '^PreToolUse:guard\.py +1 refusals' "gates reads the hook from the command when the message names another file"
S=$T/src/p; WS6=$T/ws6; mkdir -p "$S/skills/k/scripts" "$S/docs/d" "$S/rules" "$WS6/.claude/rules/handbook/p/rules" "$T/bin"
printf -- '---\nname: k\ndescription: Does k.\n---\nbody\n' > "$S/skills/k/SKILL.md"
printf '"""Guards k."""\n' > "$S/skills/k/scripts/h.py"
printf '# One\n' > "$S/docs/d/one.md"; printf '# Two\n' > "$S/docs/d/two.md"; printf 'a\tb\n' > "$S/docs/d/rows.tsv"; printf 'notes\n' > "$S/docs/d/NOTES"; mkdir -p "$S/scripts"; printf '# Sets x.\n' > "$S/scripts/env.sh"
printf '# The rule\n' > "$S/rules/p.md"; cp "$S/rules/p.md" "$WS6/.claude/rules/handbook/p/rules/p.md"
Q=$T/src/q; mkdir -p "$Q/skills/k/scripts" "$WS6/.claude/skills"; printf '"""Q."""\n' > "$Q/skills/k/scripts/qs.py"; ln -s "$S/skills/k" "$WS6/.claude/skills/k"
printf -- '---\nname: k\ndescription: The overridden k.\n---\n1\n2\n3\n4\n5\n6\n' > "$Q/skills/k/SKILL.md"
cat > "$T/bin/handbook" <<EOF
#!/bin/sh
[ -d .claude ] || exit 2
case "\$*" in
  "list --json") echo '[{"name":"q","on":true},{"name":"p","on":true},{"name":"off","on":false}]';;
  "show q --json") echo '{"dir":"$Q","adds":[{"surface":"skill","value":"skills/k"}]}';;
  "--user list --json") echo '[{"name":"u","on":true}]';;
  "--user show u --json") echo '{"dir":"$Q","adds":[{"surface":"mcp","value":"quiet"},{"surface":"mcp","value":"dot.srv"},{"surface":"mcp","value":"sp srv"},{"surface":"mcp","value":"caf\u00e9"},{"surface":"skill","value":"skills/ugone"}]}';;
  "show p --json") echo '{"dir":"$S","adds":[{"surface":"skill","value":"skills/k"},{"surface":"hook","value":"PreToolUse Bash skills/k/scripts/h.py","script":"skills/k/scripts/h.py"},{"surface":"docs","value":"docs/d"},{"surface":"rule","value":"rules/p.md"},{"surface":"hook","value":"PostToolUse Bash python3 \\"\$CLAUDE_PROJECT_DIR/.claude/hooks/r.py\\""},{"surface":"hook","value":"Stop python3 \\"\$HOME\\"/hk/v.py"},{"surface":"bin","value":"bin"},{"surface":"program","value":"pp scripts/pp.py"},{"surface":"shell","value":"scripts/env.sh"},{"surface":"hook","value":"Stop hooks/gate (gate)","script":"hooks/gate"},{"surface":"slash_command","value":"commands/gone.md"},{"surface":"agent","value":"agents/gone.md"},{"surface":"rule","value":"rules/gone.md"},{"surface":"docs","value":"docs/gone"},{"surface":"program","value":"gp scripts/gone.py"},{"surface":"hook","value":"Stop hooks/gone.py","script":"hooks/gone.py"},{"surface":"skill","value":"skills/gone"},{"surface":"bin","value":"gbin"},{"surface":"hook","value":"Stop hooks/gonex (gate)","script":"hooks/gonex"},{"surface":"hook","value":"Stop rootgonex","script":"rootgonex"},{"surface":"hook","value":"Stop python3 .claude/hooks/rel.py"},{"surface":"hook","value":"Stop echo done >/dev/null"},{"surface":"hook","value":"Stop sed -n s/a/b/p"},{"surface":"hook","value":"Stop /usr/bin/env python3 .claude/hooks/viaenv.py"},{"surface":"hook","value":"Stop sh .claude/hooks/wrap.sh python3 .claude/hooks/target.py"},{"surface":"hook","value":"Stop afplay $T/snd.aiff"},{"surface":"hook","value":"Stop python3 .claude/hooks/jr.py --config .claude/hooks/cfg.json"},{"surface":"hook","value":"Stop python3 -X dev --file=.claude/hooks/eqf.py"},{"surface":"hook","value":"Stop python3 .claude/hooks/locked.py"},{"surface":"hook","value":"Stop python3 hooks/partonly.py"},{"surface":"hook","value":"Stop echo done > /dev/null"},{"surface":"hook","value":"Stop python3 .claude/hooks/semi.py;true"}]}';;
  *) exit 2;;
esac
EOF
chmod +x "$T/bin/handbook"
P6=$T/home/.claude/projects/$(cd "$WS6" && pwd -P | sed 's#[/.]#-#g'); mkdir -p "$P6"
"$PY" -c 'import json; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","id":"r","name":"Read","input":{"file_path":".claude/rules/handbook/p/rules/p.md"}}]}}))' > "$P6/u.jsonl"
"$PY" -c 'import json,sys; print(json.dumps({"type":"attachment","attachment":{"type":"instructions","files":[{"path":sys.argv[1],"content":"x"}]}}))' "$(cd "$WS6" && pwd -P)/.claude/rules/handbook/p/rules/p.md" > "$P6/i.jsonl"
mkdir -p "$WS6/.claude/parts" "$WS6/.claude/hooks"; ln -s "$S" "$WS6/.claude/parts/p"; printf '"""Runs r."""\n' > "$WS6/.claude/hooks/r.py"; printf '"""Runs rel."""\n' > "$WS6/.claude/hooks/rel.py"; for h in viaenv target; do printf '"""Runs %s."""\n' $h > "$WS6/.claude/hooks/$h.py"; done; printf '# Wraps.\n' > "$WS6/.claude/hooks/wrap.sh"; printf 'RIFF\0\0bin' > "$T/snd.aiff"; for h in jr eqf locked semi; do printf '"""Runs %s."""\n' $h > "$WS6/.claude/hooks/$h.py"; done; printf '{}' > "$WS6/.claude/hooks/cfg.json"; chmod 000 "$WS6/.claude/hooks/locked.py"; mkdir -p "$S/hooks"; printf '"""Part only."""\n' > "$S/hooks/partonly.py"; mkdir -p "$T/home/hk"; printf '"""Runs v."""\n' > "$T/home/hk/v.py"
mkdir -p "$S/bin" "$S/scripts" "$S/hooks"; printf '#!/bin/sh\n# Gates g.\n' > "$S/hooks/gate"; printf '#!/bin/sh\n# Shims w.\nexec w "$@"\n' > "$S/bin/w"; ln -s w "$S/bin/w2"; printf '"""Runs pp."""\n' > "$S/scripts/pp.py"
"$PY" -c 'import json; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","id":"b","name":"Bash","input":{"command":"for f in a; do w2 $f; done; x=$(env X= pp)"}}]}}))' > "$P6/b.jsonl"
"$PY" -c 'import json; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","id":"s","name":"Read","input":{"file_path":".claude/parts/p/rules/p.md"}}]}}))' > "$P6/s.jsonl"
"$PY" -c 'import json,sys; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","id":"q","name":"Bash","input":{"command":sys.argv[1]}}]}}))' "grep -E 'x|w' n; git commit -m \"fix (pp) x\"" > "$P6/q.jsonl"
"$PY" -c 'import json,sys; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","id":"h","name":"Bash","input":{"command":sys.argv[1]}}]}}))' "cat <<'EOF' > f
pp is a tool
w too
EOF" > "$P6/h.jsonl"
"$PY" -c 'import json; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","id":"o","name":"Bash","input":{"command":"env -u CLAUDE_CONFIG_DIR HOME=/x w2 -c 1"}},{"type":"tool_use","id":"o2","name":"Bash","input":{"command":"cd .claude/parts/p/docs/d && head rows.tsv"}}]}}))' > "$P6/o.jsonl"
"$PY" -c 'import json; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","id":"e","name":"Bash","input":{"command":"echo \"$(sudo --user bob pp \"$(w2)\")\""}}]}}))' > "$P6/e.jsonl"
"$PY" -c 'import json; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","id":"t","name":"Bash","input":{"command":"timeout -s KILL 5 nice -n 5 stdbuf -oL pp"}}]}}))' > "$P6/t.jsonl"
"$PY" -c 'import json; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","id":"f","name":"Bash","input":{"command":"command -v w2; python3 .claude/parts/p/scripts/pp.py --x"}},{"type":"tool_use","id":"f2","name":"Read","input":{"file_path":".claude/parts/p/docs/d/NOTES"}}]}}))' > "$P6/f.jsonl"
"$PY" -c 'import json; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","id":"c","name":"mcp__caf___y","input":{}}]}}))' >> "$P6/f.jsonl"
G='\"$CLAUDE_PROJECT_DIR/.claude/parts/p/hooks/gate\"'
printf '{"type":"attachment","attachment":{"type":"hook_blocking_error","hookEvent":"Stop","blockingError":{"blockingError":"no","command":"[ -f %s ] || exit 2; %s"}}}\n' "$G" "$G" >> "$P6/h.jsonl"
printf '{"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"x","is_error":true,"content":"PreToolUse:Bash hook error: [[ -f %s ] || exit 2; %s]: no"}]}}\n' "$G" "$G" >> "$P6/t.jsonl"
printf '{"type":"attachment","attachment":{"type":"hook_success","hookEvent":"Stop","stdout":"said","command":"%s"}}\n' "$G" >> "$P6/e.jsonl"
touch -t 202001010000 "$P6/u.jsonl" "$P6/i.jsonl" "$P6/s.jsonl" "$P6/b.jsonl" "$P6/q.jsonl" "$P6/o.jsonl" "$P6/e.jsonl" "$P6/h.jsonl" "$P6/t.jsonl" "$P6/f.jsonl"; user "now" > "$P6/now.jsonl"
OUT=$(cd "$WS6" && HOME=$T/home PATH="$T/bin:$PATH" "$PY" "$M" use 10 2>&1)
has '^hook +h\.py ' "use lists a hook script under scripts/ as a hook"
has 'commands/gone\.md is missing: run handbook check' "use skips a slash command whose file is missing, and says so"
has 'agents/gone\.md is missing: run handbook check' "use skips a role card whose file is missing, and says so"
has '^u \(user\): skills/ugone is missing' "use names a user part's scope in its note"
has '^mcp +quiet +0 tools +used +0/' "use lists an MCP server a part brings that no session called"
has '^mcp +dot_srv +0 tools' "use names a part's MCP server as its tool names spell it"
has '^mcp +sp_srv +0 tools' "use reads a part's MCP server name whole, a space in it included"
has '^mcp +caf_ +1 tools +used +1/' "use spells a part's MCP server name in ASCII, one row with the calls of its tool names"
if printf '%s\n' "$OUT" | grep -Eq '^mcp +caf '; then echo "FAIL use split a server name ending in _ into two rows"; fail=1; else echo "ok   use keeps a server name ending in _ in one row"; fi
[ "$(printf '%s\n' "$OUT" | grep -c ' is missing: run handbook check')" = 11 ] && echo "ok   use notes every surface whose file is missing" || { echo "FAIL use missed a note for a missing file: $(printf '%s\n' "$OUT" | grep 'is missing')"; fail=1; }
if printf '%s\n' "$OUT" | grep -Eq '^(doc|script|hook|skill) .*(gone|gbin)'; then echo "FAIL use gave a missing file a row"; fail=1; else echo "ok   use gives a missing file no row"; fi
if printf '%s\n' "$OUT" | grep -q 'qs\.py'; then echo "FAIL use lists the scripts of an overridden skill"; fail=1; else echo "ok   use leaves out the scripts of an overridden skill"; fi
[ "$(printf '%s\n' "$OUT" | grep -c ' has no script, so its use is not measured: give its \[\[hook\]\] a script')" = 14 ] && echo "ok   use notes each hook with only a run command" || { echo "FAIL use missed a note for a hook with no script: $(printf '%s\n' "$OUT" | grep -c 'has no script')"; fail=1; }
if printf '%s\n' "$OUT" | grep -E '^hook ' | grep -Evq '^hook +(h\.py|gate) |Traceback'; then echo "FAIL use gave a hook with no script a row: $(printf '%s\n' "$OUT" | grep -E '^hook ')"; fail=1; else echo "ok   use gives a hook with no script no row"; fi
has '^hook +gate +2 lines .*used +3/10 ' "use lists a hook whose script has no extension, and counts its refusals and its printed lines"
has '^script +p/bin/w +3 lines .*used +3/10 ' "use lists each program in a part's bin folder, used where a command runs it by a link's name, past a prefix's options and inside a nested substitution, never where command -v looks it up"
has '^script +p/pp\.py .*used +4/10 ' "use counts a program where a command runs it by name or its file, past timeout, nice, stdbuf and long options, inside a double-quoted substitution too, never where a quote or a heredoc names it"
if printf '%s\n' "$OUT" | grep -q 'env\.sh'; then echo "FAIL use lists a shell file, which only the person's shell loads"; fail=1; else echo "ok   use lists no shell file, which only the person's shell loads"; fi
[ "$(printf '%s\n' "$OUT" | grep -Ec '^script +p/pp\.py ')" = 1 ] && echo "ok   use lists a program once, though its file sits in the part's scripts folder" || { echo "FAIL use lists a program twice"; fail=1; }
if printf '%s\n' "$OUT" | grep -q 'p/bin/w2'; then echo "FAIL use lists a bin link to another program twice"; fail=1; else echo "ok   use lists a bin link to another program once"; fi
has '^skill +k +5 lines' "use measures the skill file the skill link loads, not the one it overrides"
if printf '%s\n' "$OUT" | grep -q '^script .*h\.py'; then echo "FAIL use lists the hook script twice"; fail=1; else echo "ok   use lists the hook script once"; fi
has '^doc +p/docs/d/one\.md ' "use lists each file of a docs folder"
has '^doc +p/docs/d/two\.md ' "use lists every file of a docs folder"
has '^doc +p/docs/d/rows\.tsv .*used +1/10 ' "use lists a docs folder file that is not markdown, and counts a read of it by its bare name after a cd"
has '^doc +p/docs/d/NOTES .*used +1/10 ' "use counts a read of a docs folder file with no extension"
has '^doc +p/rules/p\.md .*used +3/10 ' "use counts a read of the rule copy, a read of its source in the part, and a session that loaded it at start"
OUT=$(cd "$T" && HOME=$T/home PATH="$T/bin:$PATH" "$PY" "$M" use 10 2>&1); code=$?
[ "$code" != 0 ] && echo "ok   use stops when handbook list fails" || { echo "FAIL use went on after handbook list failed: $OUT"; fail=1; }
mkdir -p "$T/home/.claude/rules/handbook/u/rules" "$T/home/.claude/parts/u/docs"; printf '# N\n' > "$T/home/.claude/parts/u/docs/n.md"; printf '# U\n' > "$T/home/.claude/rules/handbook/u/rules/u.md"
RAN=$("$PY" - "$M" "$T/home" <<'EOF'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("mine", sys.argv[1])
m = importlib.util.module_from_spec(spec)
HOME, sys.argv = sys.argv[2], [sys.argv[1]]
try:
    spec.loader.exec_module(m)
except SystemExit:
    pass
cases = {
    "cd x && \\\n  pp --y": {"cd", "pp"},
    "timeout 60 \\\n  pp": {"pp"},
    "# the user's note\npp": {"pp"},
    "ls  # a; qq $(rr)\npp": {"ls", "pp"},
    "cat <<'END-X'\nit's\nEND-X\npp": {"cat", "pp"},
    "/usr/bin/env X=1 pp": {"pp"},
    "sudo -iu bob pp": {"pp"},
    "diff <(pp) b": {"diff", "pp"},
    "if command -v qq >/dev/null; then pp; fi": {"pp"},
    "sudo command -v qq": set(),
    "echo $'it\\'s; qq'; pp": {"echo", "pp"},
    "cat <<\\EOF\nqq\nEOF\npp": {"cat", "pp"},
    "cat <<'A' > f && cat <<'B' > g\nx\nA\nqq\nB\npp": {"cat", "pp"},
    "cat <<< \"x\"\nqq\nx\npp": {"cat", "qq", "x", "pp"},
    "sudo -uroot pp": {"pp"},
    "env -uLS_COLORS pp": {"pp"},
    "xargs -IFILE pp FILE": {"pp"},
    "exec -a nm pp": {"pp"},
    "env -P /usr/bin pp": {"pp"},
    "xargs -J % pp % d": {"pp"},
    "command -pv qq; pp": {"pp"},
    "command -p -v qq": set(),
    "command -p pp": {"pp"},
    "env - pp": {"pp"},
    "pp 2>&1 qq": {"pp"},
    "ls >&2 pp": {"ls"},
    "pp &> f qq": {"pp"},
    "pp & qq": {"pp", "qq"},
    "sudo --chdir /tmp pp": {"pp"},
    "xargs --max-chars 9 pp": {"pp"},
    "xargs --delimiter , pp": {"pp"},
    "sudo -R /srv pp": {"pp"},
    "sudo --chroot /srv pp": {"pp"},
    "xargs --eof pp": {"pp"},
    "xargs --max-lines pp": {"pp"},
    "pp >| f qq": {"pp"},
    "cat <<EOF\nEOF\npp": {"cat", "pp"},
    "echo $((1+2)); pp": {"echo", "pp"},
    "x=$(( $(pp) + 1 ))": {"pp"},
    "$((pp d) && (qq e))": {"pp", "qq"},
    "echo $((1 + (2))); pp": {"echo", "pp"},
}
files = {
    "python3 ~/.local/bin/rsub": ["~/.local/bin/rsub"],
    "cat ~/.local/bin/rprog": ["~/.local/bin/rprog"],
    "cat page.1": ["page.1"],
    "cat x.md": ["x.md"],
    "cat a.md~": [],
    "cat x/a.md~ x/a.md-": [],
    "cat ~/.local/bin/rprog~": [],
    "see docs/x.md.": ["docs/x.md"],
    "cat ~/.local/bin/rprog.": ["~/.local/bin/rprog"],
    "see docs/d/NOTES.": ["docs/d/NOTES"],
}
for c, want in {"python3 r.py --out log.shtml": "r.py", "node g.mjs rules.json": "g.mjs", "x.py.bak x.py": "x.py", "python3.14 x/g.v2.py": "g.v2.py", "/a/chart.js/.claude/hooks/notify": "notify", "python3 hooks/a.py~": "?", "python3 hooks/.hid.py": ".hid.py", "node x.cjs cfg.json": "x.cjs", "bun x.ts": "x.ts"}.items():
    got = m.hook_name(c)
    print(("ok   " if got == want else "FAIL ") + f"hook_name reads {c!r} as {want}" + ("" if got == want else f", got {got}"))
hit = m.TOOL_HOOK.search('PreToolUse:Bash hook error: [[ -n "$X" ] && python3 h/x.py]: no')
print(("ok   " if hit and m.hook_name(hit.group(2)) == "x.py" else "FAIL ") + "a refusal names its hook past a [ ] test in the command")
for t, want in {"mcp__caf___y": "caf_", "mcp__a__b__t": "a__b", "mcp__tracker__get": "tracker"}.items():
    got = m.mcp_server(t)
    print(("ok   " if got == want else "FAIL ") + f"mcp_server reads {t!r} as {want}, got {got}")
for c, want in files.items():
    got = m.NAMED_FILE.findall(c)
    print(("ok   " if got == want else "FAIL ") + f"a call {c!r} names {want}" + ("" if got == want else f", got {got}"))
import os
os.environ["HOME"] = HOME
got = any(p.endswith("/.claude/rules/handbook/u/rules/u.md") for p in m.rule_files())
print(("ok   " if got else "FAIL ") + "rule_files reads the rules a user-scope part brings")
got = any(p.endswith("/.claude/parts/u/docs/n.md") for p in m.rule_files())
print(("ok   " if got else "FAIL ") + "rule_files reads the docs a user-scope part brings")
for c, want in cases.items():
    got = {x for x in m.ran(c) if x != "\0"}
    print(("ok   " if got == want else "FAIL ") + f"ran reads {c!r} as running {sorted(want)}" + ("" if got == want else f", got {sorted(got)}"))
EOF
) || { echo "FAIL the ran and file cases stopped: a case raised"; fail=1; }
printf '%s\n' "$RAN"; printf '%s\n' "$RAN" | grep -q '^FAIL' && fail=1
rm -rf "$T"; exit $fail
