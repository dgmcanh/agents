#!/bin/sh
# Usage: agents/wire.sh <workspace-dir> (a direct child of ~/workspace). Links the shared files and hooks; safe to re-run.
# rules.md loads through the workspace CLAUDE.md line @../agents/rules.md, allowed once at the first session start.
set -eu

W=${1:?usage: wire.sh <workspace-dir>}
[ -d "$W" ] || { echo "no such workspace: $W" >&2; exit 1; }
A=$(cd "$(dirname "$0")" && pwd)
V=$(cat "$A/.python-version")
command -v uv >/dev/null || { echo "uv not found: install it, https://docs.astral.sh/uv/" >&2; exit 1; }
uv python install "$V" >/dev/null 2>&1 || { echo "uv python install $V failed: nothing wired, the hooks stay on their interpreter" >&2; exit 1; }
command -v "python$V" >/dev/null || { echo "no python$V on PATH after uv python install: pin a minor version such as 3.14; nothing wired" >&2; exit 1; }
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

# The subagent roles (tester, reviewer, researcher): one directory link,
# never over a real .claude/agents folder the workspace already owns.
if [ -d .claude/agents ] && [ ! -L .claude/agents ]; then
  echo "  skip .claude/agents: a real folder, the workspace's own"
else
  link .claude/agents ../../agents/agents
fi

# Nothing in these is workspace-specific, so each is one directory link.
for s in artifact-write park peers grind planning-work claim-verify board tauri-builds remove-project mac-uninstall workspace-cleanup test-design repos-sync harness-learn harness-sync harness-change intake ui-check bug-hunt backup; do
  link ".claude/skills/$s" "../../../agents/skills/$s"
done

# The command links those skills replaced, and the folder once it is empty.
for l in .claude/commands/*.md; do
  [ -L "$l" ] && [ ! -e "$l" ] && rm "$l"
done
rmdir .claude/commands 2>/dev/null || true

# The cargo profile from tauri-builds, for every Rust tree in the workspace;
# never over a real .cargo/config.toml the workspace already owns.
if [ -f .cargo/config.toml ] && [ ! -L .cargo/config.toml ]; then
  echo "  skip .cargo/config.toml: a real file, the workspace's own"
else
  link .cargo/config.toml ../../agents/skills/tauri-builds/assets/cargo-config.toml
fi

# The Python pin and the ruff config, never over a real file the workspace owns.
for f in .python-version ruff.toml; do
  if [ -f "$f" ] && [ ! -L "$f" ]; then
    echo "  skip $f: a real file, the workspace's own"
  else
    link "$f" "../agents/$f"
  fi
done

for f in confidence.md llm-confidence-reference.md mermaid-diagrams.md plain-english-example.md claude-code definition-of-done.md work-size.md subagent-reference.md test-case-reference.md ui-check-reference.md board-reference.md board opus-5-5-effort-medium-vs-high-2026-10-24.md; do
  link ".claude/docs/$f" "../../../agents/docs/$f"
done

grep -qx '@../agents/rules.md' CLAUDE.md 2>/dev/null ||
  echo "  CLAUDE.md lacks the line @../agents/rules.md: add it, then choose 'Yes, allow external imports' at the next session start"

PY_VERSION=$V uv run --no-project --python "$V" python - <<'PY'
import json, os, pathlib, re
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text()) if p.exists() else {}
d.setdefault("permissions", {})["additionalDirectories"] = sorted(
    set(d.get("permissions", {}).get("additionalDirectories", [])) | {"../agents"})


def cmd(name):
    # a missing script exits 0: a bare `python3 missing.py` exits 2, which blocks every call the hook matches
    path = '"$CLAUDE_PROJECT_DIR/../agents/hooks/%s"' % name
    return "[ ! -f %s ] || python%s %s" % (path, os.environ["PY_VERSION"], path)


HOOK = r'"\$CLAUDE_PROJECT_DIR/\.\./agents/hooks/([\w-]+\.py)"'
OWN = re.compile(r'python[\d.]* ("\$CLAUDE_PROJECT_DIR/\.claude/hooks/[\w-]+\.py")')
OLD = re.compile(r'(?:\[ ! -f %s \] \|\| )?python[\d.]* %s' % (HOOK.replace(r"([\w-]+\.py)", r"[\w-]+\.py"), HOOK))
for event in d.setdefault("hooks", {}).values():
    for g in event:
        for h in g.get("hooks", []):
            m = OLD.fullmatch(h.get("command", ""))
            if m:
                h["command"] = cmd(m.group(1))
            # a workspace's own hook keeps its form and moves to the pinned interpreter
            if "command" in h:
                h["command"] = OWN.sub(r"python%s \1" % os.environ["PY_VERSION"], h["command"])
# rules.md loads through the CLAUDE.md import now, so the hooks that printed it go
starts = d["hooks"].get("SessionStart", [])
for g in starts:
    g["hooks"] = [h for h in g.get("hooks", []) if "load-rules.py" not in h.get("command", "")
                  and h.get("command") != 'cat "$CLAUDE_PROJECT_DIR/../agents/rules.md"']
starts[:] = [g for g in starts if g["hooks"]]
if not starts:
    d["hooks"].pop("SessionStart", None)

# the comment cap: PreToolUse, so it refuses the write instead of nagging after it,
# and Read is in the matcher so the cap is stated before the first code file is written
GUARD = cmd("comment-length.py")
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
COUNT = cmd("no-counting.py")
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
GATE = cmd("board-gate.py")
for g in pre:
    if g.get("matcher") == "Edit|MultiEdit|Write|Read":
        if not any(h.get("command") == GATE for h in g.get("hooks", [])):
            g["hooks"].append({"type": "command", "command": GATE})
        break
# no (<person>, <date>) tag in a rule file: refused on Edit/Write, re-read after a Bash write
ATTR = cmd("no-attribution.py")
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
# the UI rules, stated on a session's first UI-file edit; the Bash group covers a shell write
UIR = cmd("ui-rules.py")
for g in pre:
    if g.get("matcher") == "Edit|MultiEdit|Write|Read":
        if not any(h.get("command") == UIR for h in g.get("hooks", [])):
            g["hooks"].append({"type": "command", "command": UIR})
        break
group = next((g for g in post if g.get("matcher") == "Bash"), None)
if group is None:
    group = {"matcher": "Bash", "hooks": []}
    post.append(group)
if not any(h.get("command") == UIR for h in group["hooks"]):
    group["hooks"].append({"type": "command", "command": UIR})
# the Definition of Done: at a first push, a PR create, ready or body edit, a status cell, and a done claim
DOD = cmd("dod-gate.py")
# a tracker transition is no longer gated: an older wiring's group for it is dropped
pre[:] = [g for g in pre if not (g.get("matcher") == ".*transitionJiraIssue"
          and all("dod-gate.py" in h.get("command", "") for h in g.get("hooks", [])))]
for matcher, event in (("Bash", "PreToolUse"), ("Edit|MultiEdit|Write|Read", "PreToolUse"), (None, "Stop")):
    groups = d["hooks"].setdefault(event, [])
    group = next((g for g in groups if g.get("matcher") == matcher), None)
    if group is None:
        group = {"hooks": []} if matcher is None else {"matcher": matcher, "hooks": []}
        groups.append(group)
    if not any(h.get("command") == DOD for h in group["hooks"]):
        group["hooks"].append({"type": "command", "command": DOD})
# retired hooks an older wiring added; the spawn depth setting below does no-nested-agents' job
RETIRED = ("confidence-gate.py", "context-watch.py", "no-nested-agents.py")
for event, groups in list(d["hooks"].items()):
    for g in groups:
        g["hooks"] = [h for h in g.get("hooks", []) if not any(r in h.get("command", "") for r in RETIRED)]
    groups[:] = [g for g in groups if g["hooks"]]
group = next((g for g in pre if g.get("matcher") == "Agent"), None)
if group is None:
    group = {"matcher": "Agent", "hooks": []}
    pre.append(group)
# a subagent runs only external research, a test pass or a review; the hook refuses the other agent types and forks
SCOPE = cmd("subagent-scope.py")
if not any(h.get("command") == SCOPE for h in group["hooks"]):
    group["hooks"].append({"type": "command", "command": SCOPE})
# a cargo target/ over the cap is cleaned at session start, in the background
CAP = '"$CLAUDE_PROJECT_DIR/../agents/skills/tauri-builds/scripts/cap-targets.sh"'
CAP = '[ ! -f %s ] || sh %s "$CLAUDE_PROJECT_DIR"' % (CAP, CAP)
starts = d["hooks"].setdefault("SessionStart", [])
cap = next((h for g in starts for h in g.get("hooks", []) if h.get("command") == CAP), None)
if cap is None:
    cap = {"type": "command", "command": CAP}
    starts.append({"hooks": [cap]})
cap.update({"async": True, "timeout": 600})
# a CARGO_TARGET_DIR naming another checkout's target/ is refused: the checkouts would swap builds (tauri-builds)
CT = cmd("cargo-target.py")
group = next((g for g in pre if g.get("matcher") == "Bash"), None)
if group is None:
    group = {"matcher": "Bash", "hooks": []}
    pre.append(group)
if not any(h.get("command") == CT for h in group["hooks"]):
    group["hooks"].append({"type": "command", "command": CT})
# past the default 1% listing budget the least-invoked skills lose their descriptions
d["skillListingBudgetFraction"] = 0.02
# no fork and no nested spawn, by the documented settings; the hooks refuse the agent types
deny = d.setdefault("permissions", {}).setdefault("deny", [])
if "Agent(fork)" not in deny:
    deny.append("Agent(fork)")
# peerctl starts, drives and closes peer sessions; without the rule auto mode refuses a session that may run it
allow = d["permissions"].setdefault("allow", [])
# peerctl moved from the park skill to its own
allow[:] = [r for r in allow if r != "Bash(uv run ../agents/skills/park/scripts/peerctl.py:*)"]
if "Bash(uv run ../agents/skills/peers/scripts/peerctl.py:*)" not in allow:
    allow.append("Bash(uv run ../agents/skills/peers/scripts/peerctl.py:*)")
d.setdefault("env", {})["CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH"] = "1"
# the summary requests re-send each running subagent's whole context every 30 seconds
d["env"]["CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES"] = "1"
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(json.dumps(d, indent=2) + "\n")
print("  .claude/settings.json: comment-cap, no-counting, board gate, UI rules, context watch, nested-agent, subagent-scope, Definition of Done, cargo target guard and cargo target cap hooks, Agent(fork) denied, no nested spawns, subagent progress summaries off, peerctl allowed, ../agents in additionalDirectories")
PY

echo "done. Real files still owned by this workspace:"
echo "  CLAUDE.md, .claude/settings*.json,"
echo "  .claude/skills/{writing,manual-test}/SKILL.md, workspace-only skills,"
echo "  .claude/docs/{doc-rules,pr-workflow}.md, .claude/docs/README.md"
