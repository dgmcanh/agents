#!/bin/sh
# Wires a temp workspace holding old-format hooks; FAIL lines and exit 1 on any.
A=$(cd "$(dirname "$0")/../.." && pwd)
T=$(mktemp -d); WS=$T/ws; mkdir -p "$WS/.claude" "$T/agents/hooks"
V=$(cat "$A/.python-version"); cp "$A/.python-version" "$A/ruff.toml" "$T/agents/"
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
OLD='python3 \"$CLAUDE_PROJECT_DIR/../agents/hooks/'
cat > "$WS/.claude/settings.json" <<EOF
{"hooks": {"SessionStart": [{"hooks": [
  {"type": "command", "command": "${OLD}load-rules.py\" 1"},
  {"type": "command", "command": "echo hi"},
  {"type": "prompt", "prompt": "check it"}]}],
 "Stop": [{"hooks": [{"type": "command", "command": "${OLD}confidence-gate.py\""}]}],
 "PostToolUse": [{"hooks": [{"type": "command", "command": "${OLD}context-watch.py\""}]}],
 "PreToolUse": [{"matcher": ".*transitionJiraIssue", "hooks": [{"type": "command", "command": "${OLD}dod-gate.py\""}]},
  {"matcher": "Agent", "hooks": [{"type": "command", "command": "${OLD}no-nested-agents.py\""}, {"type": "command", "command": "${OLD}subagent-scope.py\""}]},
  {"matcher": "Edit|MultiEdit|Write|Read", "hooks": [
  {"type": "command", "command": "${OLD}comment-length.py\""},
  {"type": "command", "command": "${OLD}no-attribution.py\""},
  {"type": "command", "command": "[ ! -f \"\$CLAUDE_PROJECT_DIR/../agents/hooks/git-guard.py\" ] || ${OLD}git-guard.py\""},
  {"type": "command", "command": "python3 \"\$CLAUDE_PROJECT_DIR/.claude/hooks/own.py\""}]}]}}
EOF
printf '# CLAUDE.md\n' > "$WS/CLAUDE.md"
out=$(sh "$A/wire.sh" "$WS" 2>&1)
S=$WS/.claude/settings.json
q() { python3.14 -c "import json,sys; d=json.load(open('$S')); h=[x['command'] for e in d['hooks'].values() for g in e for x in g['hooks'] if 'command' in x]; $1" ; }
ok "$(q 'print(sum("load-rules" in c for c in h))')" 0 "the load-rules hooks are gone"
ok "$(q 'print("echo hi" in h)')" True "an unrelated SessionStart hook stays"
ok "$(q 'print(sum("confidence-gate" in c for c in h), sum("dod-gate" in c for g in d["hooks"]["Stop"] for c in [x["command"] for x in g["hooks"]]))')" "0 1" "a stale confidence-gate Stop hook is gone and the Stop event keeps the Definition of Done gate"
ok "$(q 'print([g["matcher"] for g in d["hooks"]["PreToolUse"] if "Jira" in g.get("matcher", "")])')" "[]" "the Jira transition matcher of an older Definition of Done wiring is gone"
ok "$(python3.14 -c "import json; d=json.load(open('$S')); print(*(a in d['permissions']['deny'] for a in ('Agent(fork)', 'Agent(Explore)', 'Agent(Plan)')), d['env']['CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH'])")" "True True True 1" "forks and the Explore and Plan agents are denied and nested spawns are off"
ok "$(python3.14 -c "import json; print(json.load(open('$S'))['env']['CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES'])")" "1" "subagent progress summaries are off"
ok "$(python3.14 -c "import json; print(json.load(open('$S'))['env']['CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR'])")" "1" "a cd never carries to the next Bash call"
ok "$(python3.14 -c "import json; d=json.load(open('$S'))['hooks']; f=lambda ev,m,n: sum(n in x['command'] for g in d[ev] if g.get('matcher')==m for x in g['hooks']); print(f('PreToolUse','Edit|MultiEdit|Write|Read','ui-rules.py'), f('PostToolUse','Bash','ui-rules.py'))")" "1 1" "the UI rules hook sits on edits and Bash writes"
ok "$(q 'print(*(sum(n in c for c in h) for n in ("no-nested-agents", "context-watch", "subagent-scope", "no-attribution")))')" "0 0 0 0" "the retired hooks are gone"
ok "$(python3.14 -c "import json; d=json.load(open('$S')); print(all(g['hooks'] for e in d['hooks'].values() for g in e))")" "True" "no hook group is left empty"
ok "$(python3.14 -c "import json; d=json.load(open('$S')); print([x for e in d['hooks'].values() for g in e for x in g['hooks'] if x.get('type') == 'prompt'])")" "[{'type': 'prompt', 'prompt': 'check it'}]" "a prompt hook is left as it is"
guarded=$(python3.14 - "$S" "$V" <<'PY'
import json, re, sys
d = json.load(open(sys.argv[1]))
rx = r'\[ ! -f "\$CLAUDE_PROJECT_DIR/\.\./agents/hooks/([\w-]+\.py)" \] \|\| python' + re.escape(sys.argv[2]) + r' "\$CLAUDE_PROJECT_DIR/\.\./agents/hooks/\1"'
print(all(re.fullmatch(rx, x["command"]) for e in d["hooks"].values() for g in e for x in g["hooks"] if "agents/hooks" in x.get("command", "")))
PY
)
ok "$guarded" True "every shared hook command is guarded and starts the pinned interpreter"
ok "$(q 'print(sum("agents/hooks/git-guard.py" in c for c in h))')" 1 "an older guarded python3 hook command is rewritten, not duplicated"
ok "$(q 'print(("python%s \"$CLAUDE_PROJECT_DIR/.claude/hooks/own.py\"" % "'"$V"'") in h)')" True "a workspace's own hook command moves to the pinned interpreter, its form kept"
ok "$(readlink "$WS/.python-version") $(readlink "$WS/ruff.toml")" "../agents/.python-version ../agents/ruff.toml" "the workspace links the shared Python pin and ruff config"
ok "$(cd "$WS" && uv run python -c 'import sys; print("%d.%d" % sys.version_info[:2])')" "$V" "uv run python in the workspace starts the pinned version"
ok "$(python3.14 -c "import json; d=json.load(open('$S')); print([(x.get('async'), x.get('timeout')) for g in d['hooks']['SessionStart'] for x in g['hooks'] if 'tauri-builds/scripts/cap-targets.sh' in x.get('command', '')])")" "[(True, 600)]" "the cargo target cap runs at session start, in the background, with 600 seconds to finish"
ok "$(q 'print(all(len(g["hooks"]) == len({x.get("command", id(x)) for x in g["hooks"]}) for e in d["hooks"].values() for g in e))')" True "no hook appears twice in a group"
ok "$(printf '%s' "$out" | grep -c '@../agents/rules.md')" 1 "a CLAUDE.md without the import gets a warning"
cmd=$(q 'print(next(c for c in h if "comment-length" in c))')
ok "$(CLAUDE_PROJECT_DIR=$T/nowhere/ws sh -c "$cmd" </dev/null; echo $?)" 0 "a missing hook script exits 0"
printf 'import sys\nsys.exit(2)\n' > "$T/agents/hooks/comment-length.py"
ok "$(CLAUDE_PROJECT_DIR=$WS sh -c "$cmd" </dev/null 2>/dev/null; echo $?)" 2 "a present hook keeps its exit 2"
before=$(cat "$S"); sh "$A/wire.sh" "$WS" >/dev/null 2>&1
ok "$(cat "$S")" "$before" "a second run changes nothing"
WS2=$T/own; mkdir -p "$WS2/.claude"; printf '3.12\n' > "$WS2/.python-version"; printf '# CLAUDE.md\n@../agents/rules.md\n' > "$WS2/CLAUDE.md"
out2=$(sh "$A/wire.sh" "$WS2" 2>&1)
ok "$([ -L "$WS2/.python-version" ] && echo link || cat "$WS2/.python-version")" 3.12 "a pin file the workspace owns is kept"
ok "$(printf '%s' "$out2" | grep -c 'skip .python-version')" 1 "keeping the workspace's own pin file is reported"
mkdir -p "$T/bad"; cp "$A/wire.sh" "$T/bad/"; printf '3.99\n' > "$T/bad/.python-version"; WS3=$T/ws3; mkdir -p "$WS3/.claude"; cp "$S" "$WS3/.claude/settings.json"
sh "$T/bad/wire.sh" "$WS3" >/dev/null 2>&1; rc=$?
ok "$([ $rc -ne 0 ] && echo failed) $(cmp -s "$S" "$WS3/.claude/settings.json" && echo unchanged)" "failed unchanged" "a pin uv cannot install stops the wiring before any hook command changes"
mkdir -p "$T/patch"; cp "$A/wire.sh" "$T/patch/"; python$V -c 'import platform; print(platform.python_version())' > "$T/patch/.python-version"; WS4=$T/ws4; mkdir -p "$WS4/.claude"; cp "$S" "$WS4/.claude/settings.json"
sh "$T/patch/wire.sh" "$WS4" >/dev/null 2>&1; rc=$?
ok "$([ $rc -ne 0 ] && echo failed) $(cmp -s "$S" "$WS4/.claude/settings.json" && echo unchanged)" "failed unchanged" "a pin with no python<pin> command on PATH stops the wiring before any hook command changes"
rm -rf "$T"; exit $fail
