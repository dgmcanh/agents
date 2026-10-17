#!/bin/sh
# Wire a workspace to the shared agent setup in ./agents.
# Usage: agents/wire.sh <workspace-dir>   (a direct child of ~/workspace)
#
# Symlinks the shared files that Claude Code reads by path, and adds the
# SessionStart hook that loads rules.md (a CLAUDE.md @import cannot reach
# outside its own project tree, so the hook is the only way in).
# Workspace-specific files are left alone. Safe to re-run.
set -eu

W=${1:?usage: wire.sh <workspace-dir>}
[ -d "$W" ] || { echo "no such workspace: $W" >&2; exit 1; }
cd "$W"

link() { # link <link-path> <target-relative-to-link-dir>
  rm -rf "$1"
  mkdir -p "$(dirname "$1")"
  ln -s "$2" "$1"
  echo "  $1 -> $2"
}

echo "wiring $W"

link .claude/skills/writing/references ../../../../agents/skills/writing/references

# manual-test: shared runbook + browser scripts; SKILL.md is the workspace's own
# router, so it is only linked when the workspace has not written one.
link .claude/skills/manual-test/references ../../../../agents/skills/manual-test/references
link .claude/skills/manual-test/scripts ../../../../agents/skills/manual-test/scripts
[ -e .claude/skills/manual-test/SKILL.md ] ||
  link .claude/skills/manual-test/SKILL.md ../../../../agents/skills/manual-test/SKILL.md

# The crew roles (leader, architect, researcher, developer, tester): one directory link,
# never over a real .claude/agents folder the workspace already owns.
if [ -d .claude/agents ] && [ ! -L .claude/agents ]; then
  echo "  skip .claude/agents: a real folder, the workspace's own"
else
  link .claude/agents ../../agents/agents
fi

# Nothing in these is workspace-specific, so each is one directory link.
for s in create-interactive-page park planning-work verify-a-claim mode-pick peer-spawn board tauri-builds self-improve; do
  link ".claude/skills/$s" "../../../agents/skills/$s"
done

# The cargo profile from tauri-builds, for every Rust tree in the workspace;
# never over a real .cargo/config.toml the workspace already owns.
if [ -f .cargo/config.toml ] && [ ! -L .cargo/config.toml ]; then
  echo "  skip .cargo/config.toml: a real file, the workspace's own"
else
  link .cargo/config.toml ../../agents/skills/tauri-builds/assets/cargo-config.toml
fi

for f in mermaid-diagrams.md plain-english-example.md tauri-startup-time.md claude-code crew.md definition-of-done.md work-size.md; do
  link "docs/agents/$f" "../../../agents/docs/$f"
done

python3 - <<'PY'
import json, pathlib
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text()) if p.exists() else {}
d.setdefault("permissions", {})["additionalDirectories"] = sorted(
    set(d.get("permissions", {}).get("additionalDirectories", [])) | {"../agents"})
CAT = 'cat "$CLAUDE_PROJECT_DIR/../agents/rules.md"'
groups = d.setdefault("hooks", {}).setdefault("SessionStart", [])
already = any(h.get("command") == CAT for g in groups for h in g.get("hooks", []))
if not already:
    groups.append({"hooks": [{"type": "command", "command": CAT}]})

# the comment cap: PreToolUse, so it refuses the write instead of nagging after it,
# and Read is in the matcher so the cap is stated before the first code file is written
GUARD = 'python3 "$CLAUDE_PROJECT_DIR/../agents/hooks/comment-length.py"'
pre = d["hooks"].setdefault("PreToolUse", [])
for g in pre:
    if any(h.get("command") == GUARD for h in g.get("hooks", [])):
        g["matcher"] = "Edit|MultiEdit|Write|Read"
        break
else:
    pre.append({"matcher": "Edit|MultiEdit|Write|Read",
                "hooks": [{"type": "command", "command": GUARD}]})
# the counting rule: refused on Edit/Write of a markdown file, stated once on the first Read,
# and re-read after a Bash write, which is the path the Edit/Write guard cannot see
COUNT = 'python3 "$CLAUDE_PROJECT_DIR/../agents/hooks/no-counting.py"'
for g in pre:
    if g.get("matcher") == "Edit|MultiEdit|Write|Read":
        if not any(h.get("command") == COUNT for h in g.get("hooks", [])):
            g["hooks"].append({"type": "command", "command": COUNT})
        break
else:
    pre.append({"matcher": "Edit|MultiEdit|Write|Read",
                "hooks": [{"type": "command", "command": COUNT}]})
post = d["hooks"].setdefault("PostToolUse", [])
if not any(h.get("command") == COUNT for g in post for h in g.get("hooks", [])):
    post.append({"matcher": "Bash", "hooks": [{"type": "command", "command": COUNT}]})
# the board gate: an edit in a tree whose branch carries a ticket id needs a board item at building
GATE = 'python3 "$CLAUDE_PROJECT_DIR/../agents/hooks/board-gate.py"'
for g in pre:
    if g.get("matcher") == "Edit|MultiEdit|Write|Read":
        if not any(h.get("command") == GATE for h in g.get("hooks", [])):
            g["hooks"].append({"type": "command", "command": GATE})
        break
# no (<person>, <date>) tag in a rule file: refused on Edit/Write, re-read after a Bash write
ATTR = 'python3 "$CLAUDE_PROJECT_DIR/../agents/hooks/no-attribution.py"'
for g in pre:
    if g.get("matcher") == "Edit|MultiEdit|Write|Read":
        if not any(h.get("command") == ATTR for h in g.get("hooks", [])):
            g["hooks"].append({"type": "command", "command": ATTR})
        break
if not any(h.get("command") == ATTR for g in post for h in g.get("hooks", [])):
    group = next((g for g in post if g.get("matcher") == "Bash"), None)
    if group is None:
        group = {"matcher": "Bash", "hooks": []}
        post.append(group)
    group["hooks"].append({"type": "command", "command": ATTR})
# the Definition of Done: at every submission (commit, push, PR, tracker transition, status cell) and at a done claim
DOD = 'python3 "$CLAUDE_PROJECT_DIR/../agents/hooks/dod-gate.py"'
for matcher, event in (("Bash", "PreToolUse"), ("Edit|MultiEdit|Write|Read", "PreToolUse"),
                       (".*transitionJiraIssue", "PreToolUse"), (None, "Stop")):
    groups = d["hooks"].setdefault(event, [])
    group = next((g for g in groups if g.get("matcher") == matcher), None)
    if group is None:
        group = {"hooks": []} if matcher is None else {"matcher": matcher, "hooks": []}
        groups.append(group)
    if not any(h.get("command") == DOD for h in group["hooks"]):
        group["hooks"].append({"type": "command", "command": DOD})
# a subagent spawns no agent of its own; the hook refuses only calls that carry agent_id
NEST = 'python3 "$CLAUDE_PROJECT_DIR/../agents/hooks/no-nested-agents.py"'
group = next((g for g in pre if g.get("matcher") == "Agent"), None)
if group is None:
    group = {"matcher": "Agent", "hooks": []}
    pre.append(group)
if not any(h.get("command") == NEST for h in group["hooks"]):
    group["hooks"].append({"type": "command", "command": NEST})
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(json.dumps(d, indent=2) + "\n")
print("  .claude/settings.json: SessionStart, comment-cap, no-counting, board gate, nested-agent and Definition of Done hooks, ../agents in additionalDirectories")
PY

echo "done. Real files still owned by this workspace:"
echo "  CLAUDE.md, .claude/settings*.json,"
echo "  .claude/skills/{writing,manual-test}/SKILL.md, workspace-only skills,"
echo "  docs/agents/{doc-rules,pr-workflow}.md, docs/agents/README.md"
