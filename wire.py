#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Link the shared agent files and hooks into one workspace; safe to re-run.

usage: uv run agents/wire.py <workspace-dir>   (a direct child of ~/workspace)
rules.md loads through the workspace CLAUDE.md line @../agents/rules.md, allowed once at the first session start.
"""

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

A = pathlib.Path(__file__).resolve().parent
SKILLS = (
    "artifact-write park peers peer-build grind planning-work claim-verify board tauri-builds remove-project mac-uninstall "
    "workspace-cleanup test-design repos-sync harness-learn harness-sync harness-change intake ui-check bug-hunt backup"
).split()
DOCS = (
    "confidence.md llm-confidence-reference.md plain-english-example.md claude-code definition-of-done.md work-size.md "
    "subagent-reference.md test-case-reference.md ui-check-reference.md board-reference.md board "
    "opus-5-5-effort-medium-vs-high-2026-10-24.md"
).split()


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def link(path, target):
    p = pathlib.Path(path)
    if p.is_symlink() or p.is_file():
        p.unlink()
    elif p.is_dir():
        shutil.rmtree(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.symlink_to(target)
    print(f"  {path} -> {target}")


def own_or_link(path, target):
    """Never over a real file or folder the workspace already owns."""
    p = pathlib.Path(path)
    if p.exists() and not p.is_symlink():
        print(f"  skip {path}: a real {'folder' if p.is_dir() else 'file'}, the workspace's own")
    else:
        link(path, target)


def links():
    link(".claude/skills/writing/references", "../../../../agents/skills/writing/references")
    # manual-test: shared runbook + browser scripts; SKILL.md is the workspace's own router
    link(".claude/skills/manual-test/references", "../../../../agents/skills/manual-test/references")
    link(".claude/skills/manual-test/scripts", "../../../../agents/skills/manual-test/scripts")
    if not os.path.lexists(".claude/skills/manual-test/SKILL.md"):
        link(".claude/skills/manual-test/SKILL.md", "../../../../agents/skills/manual-test/SKILL.md")
    # the subagent roles (tester, reviewer, researcher), never over a real .claude/agents folder
    own_or_link(".claude/agents", "../../agents/agents")
    for s in SKILLS:
        link(f".claude/skills/{s}", f"../../../agents/skills/{s}")
    # the command links those skills replaced, and the folder once it is empty
    for c in pathlib.Path(".claude/commands").glob("*.md"):
        if c.is_symlink() and not c.exists():
            c.unlink()
    try:
        pathlib.Path(".claude/commands").rmdir()
    except OSError:
        pass
    # the cargo profile from tauri-builds, for every Rust tree in the workspace
    own_or_link(".cargo/config.toml", "../../agents/skills/tauri-builds/assets/cargo-config.toml")
    for f in (".python-version", "ruff.toml"):
        own_or_link(f, f"../agents/{f}")
    for f in DOCS:
        link(f".claude/docs/{f}", f"../../../agents/docs/{f}")

def settings(V):
    p = pathlib.Path(".claude/settings.json")
    d = json.loads(p.read_text()) if p.exists() else {}
    d.setdefault("permissions", {})["additionalDirectories"] = sorted(
        set(d.get("permissions", {}).get("additionalDirectories", [])) | {"../agents"}
    )

    def cmd(name):
        # a missing script exits 0: a bare `python3 missing.py` exits 2, which blocks every call the hook matches
        path = '"$CLAUDE_PROJECT_DIR/../agents/hooks/%s"' % name
        return "[ ! -f %s ] || python%s %s" % (path, V, path)

    HOOK = r'"\$CLAUDE_PROJECT_DIR/\.\./agents/hooks/([\w-]+\.py)"'
    OWN = re.compile(r'python[\d.]* ("\$CLAUDE_PROJECT_DIR/\.claude/hooks/[\w-]+\.py")')
    OLD = re.compile(r"(?:\[ ! -f %s \] \|\| )?python[\d.]* %s" % (HOOK.replace(r"([\w-]+\.py)", r"[\w-]+\.py"), HOOK))
    for event in d.setdefault("hooks", {}).values():
        for g in event:
            for h in g.get("hooks", []):
                m = OLD.fullmatch(h.get("command", ""))
                if m:
                    h["command"] = cmd(m.group(1))
                # a workspace's own hook keeps its form and moves to the pinned interpreter
                if "command" in h:
                    h["command"] = OWN.sub(r"python%s \1" % V, h["command"])
    # rules.md loads through the CLAUDE.md import now, so the hooks that printed it go
    starts = d["hooks"].get("SessionStart", [])
    for g in starts:
        g["hooks"] = [
            h
            for h in g.get("hooks", [])
            if "load-rules.py" not in h.get("command", "")
            and h.get("command") != 'cat "$CLAUDE_PROJECT_DIR/../agents/rules.md"'
        ]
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
        pre.append({"matcher": "Edit|MultiEdit|Write|Read", "hooks": [{"type": "command", "command": GUARD}]})
    # the counting rule: refused on Edit/Write of a markdown file, stated once on the first Read,
    # and re-read after a Bash write, which is the path the Edit/Write guard cannot see
    COUNT = cmd("no-counting.py")
    for g in pre:
        if g.get("matcher") == "Edit|MultiEdit|Write|Read":
            if not any(h.get("command") == COUNT for h in g.get("hooks", [])):
                g["hooks"].append({"type": "command", "command": COUNT})
            break
    else:
        pre.append({"matcher": "Edit|MultiEdit|Write|Read", "hooks": [{"type": "command", "command": COUNT}]})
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
    # and a Bash call that writes a code file, the way round the Edit/Write gate
    bash_pre = next((g for g in pre if g.get("matcher") == "Bash"), None)
    if bash_pre is None:
        bash_pre = {"matcher": "Bash", "hooks": []}
        pre.append(bash_pre)
    if not any(h.get("command") == GATE for h in bash_pre["hooks"]):
        bash_pre["hooks"].append({"type": "command", "command": GATE})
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
    # the skill lint: a skill file's description length and script paths, refused before the write
    SKL = cmd("skill-lint.py")
    for g in pre:
        if g.get("matcher") == "Edit|MultiEdit|Write|Read":
            if not any(h.get("command") == SKL for h in g.get("hooks", [])):
                g["hooks"].append({"type": "command", "command": SKL})
            break
    if not any(h.get("command") == SKL for h in group["hooks"]):
        group["hooks"].append({"type": "command", "command": SKL})
    # the React + Tailwind rule: a class constant in a .tsx or .jsx file, refused before the write
    TWC = cmd("tailwind-classes.py")
    for g in pre:
        if g.get("matcher") == "Edit|MultiEdit|Write|Read":
            if not any(h.get("command") == TWC for h in g.get("hooks", [])):
                g["hooks"].append({"type": "command", "command": TWC})
            break
    if not any(h.get("command") == TWC for h in group["hooks"]):
        group["hooks"].append({"type": "command", "command": TWC})
    # the Definition of Done: a first push, a PR create, ready or body edit, a reviewer or tester spawn, a status cell, a done claim
    DOD = cmd("dod-gate.py")
    # a tracker transition is no longer gated: an older wiring's group for it is dropped
    pre[:] = [
        g
        for g in pre
        if not (
            g.get("matcher") == ".*transitionJiraIssue"
            and all("dod-gate.py" in h.get("command", "") for h in g.get("hooks", []))
        )
    ]
    hooked = (
        ("Bash", "PreToolUse"),
        ("Agent", "PreToolUse"),
        ("Edit|MultiEdit|Write|Read", "PreToolUse"),
        (None, "Stop"),
    )
    for matcher, event in hooked:
        groups = d["hooks"].setdefault(event, [])
        group = next((g for g in groups if g.get("matcher") == matcher), None)
        if group is None:
            group = {"hooks": []} if matcher is None else {"matcher": matcher, "hooks": []}
            groups.append(group)
        if not any(h.get("command") == DOD for h in group["hooks"]):
            group["hooks"].append({"type": "command", "command": DOD})
    # retired hooks an older wiring added; the spawn depth setting and the deny rules below do the agent hooks' jobs
    RETIRED = (
        "confidence-gate.py",
        "context-watch.py",
        "no-nested-agents.py",
        "subagent-scope.py",
        "no-attribution.py",
    )
    for event, groups in list(d["hooks"].items()):
        for g in groups:
            g["hooks"] = [h for h in g.get("hooks", []) if not any(r in h.get("command", "") for r in RETIRED)]
        groups[:] = [g for g in groups if g["hooks"]]
    # a cargo target/ over the cap is cleaned at session start, in the background
    CAP = '"$CLAUDE_PROJECT_DIR/../agents/skills/tauri-builds/scripts/cap-targets.py"'
    CAP = '[ ! -f %s ] || python%s %s "$CLAUDE_PROJECT_DIR"' % (CAP, V, CAP)
    starts = d["hooks"].setdefault("SessionStart", [])
    # the shell cap an older wiring added
    for g in starts:
        g["hooks"] = [
            h for h in g.get("hooks", []) if "tauri-builds/scripts/cap-targets.sh" not in h.get("command", "")
        ]
    starts[:] = [g for g in starts if g["hooks"]]
    cap = next((h for g in starts for h in g.get("hooks", []) if h.get("command") == CAP), None)
    if cap is None:
        cap = {"type": "command", "command": CAP}
        starts.append({"hooks": [cap]})
    cap.update({"async": True, "timeout": 600})
    # a bare python3 in a Bash call starts the pinned uv Python: bin/ goes first on the PATH Claude Code's Bash reads
    PYP = (
        '[ -z "$CLAUDE_ENV_FILE" ] || printf \'export PATH="%s/../agents/bin:$PATH"\\n\' '
        '"$CLAUDE_PROJECT_DIR" >> "$CLAUDE_ENV_FILE"'
    )
    if not any(h.get("command") == PYP for g in starts for h in g.get("hooks", [])):
        starts.append({"hooks": [{"type": "command", "command": PYP}]})
    # a CARGO_TARGET_DIR naming another checkout's target/ is refused: the checkouts would swap builds (tauri-builds)
    CT = cmd("cargo-target.py")
    group = next((g for g in pre if g.get("matcher") == "Bash"), None)
    if group is None:
        group = {"matcher": "Bash", "hooks": []}
        pre.append(group)
    if not any(h.get("command") == CT for h in group["hooks"]):
        group["hooks"].append({"type": "command", "command": CT})
    # a wildcard or age pick in a shared temp folder lands on another run's files
    TR = cmd("tmp-rm.py")
    if not any(h.get("command") == TR for h in group["hooks"]):
        group["hooks"].append({"type": "command", "command": TR})
    # rustfmt given a file rewrites every module it declares too, another session's files among them
    RG = cmd("rustfmt-guard.py")
    if not any(h.get("command") == RG for h in group["hooks"]):
        group["hooks"].append({"type": "command", "command": RG})
    # a session the user asked to park at a weekly usage level hears it from this hook; every other session hears nothing
    UA = cmd("usage-alert.py")
    if not any(h.get("command") == UA for g in post for h in g.get("hooks", [])):
        post.append({"hooks": [{"type": "command", "command": UA}]})
    # past the default 1% listing budget the least-invoked skills lose their descriptions
    d["skillListingBudgetFraction"] = 0.02
    # no fork, no agent built for local search or planning, and no nested spawn, by the documented settings
    deny = d.setdefault("permissions", {}).setdefault("deny", [])
    for agent in ("Agent(fork)", "Agent(Explore)", "Agent(Plan)"):
        if agent not in deny:
            deny.append(agent)
    # peerctl starts, drives and closes peer sessions; without the rule auto mode refuses a session that may run it
    allow = d["permissions"].setdefault("allow", [])
    # peerctl moved from the park skill to its own
    allow[:] = [r for r in allow if r != "Bash(uv run ../agents/skills/park/scripts/peerctl.py:*)"]
    if "Bash(uv run ../agents/skills/peers/scripts/peerctl.py:*)" not in allow:
        allow.append("Bash(uv run ../agents/skills/peers/scripts/peerctl.py:*)")
    d.setdefault("env", {})["CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH"] = "1"
    # the summary requests re-send each running subagent's whole context every 30 seconds
    d["env"]["CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES"] = "1"
    # a cd that carried over sent parallel calls to the wrong folder, or auto mode denied them with no verdict
    d["env"]["CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR"] = "1"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2) + "\n")
    print(
        "  .claude/settings.json: comment-cap, no-counting, board gate, UI rules, Tailwind class constants, Definition of Done, cargo target guard, temp pick guard, rustfmt in-place guard, cargo target cap and usage alert hooks, Agent(fork), Agent(Explore) and Agent(Plan) denied, no nested spawns, subagent progress summaries off, Bash back at the root after each call, peerctl allowed, ../agents in additionalDirectories"
    )


def main(argv):
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(__doc__, file=sys.stderr if argv[:1] not in (["-h"], ["--help"]) else sys.stdout)
        return 0 if argv[:1] in (["-h"], ["--help"]) else 2
    ws = pathlib.Path(argv[0])
    if not ws.is_dir():
        die(f"no such workspace: {ws}")
    V = (A / ".python-version").read_text().strip()
    if not shutil.which("uv"):
        die("uv not found: install it, https://docs.astral.sh/uv/")
    if subprocess.run(["uv", "python", "install", V], capture_output=True).returncode:
        die(f"uv python install {V} failed: nothing wired, the hooks stay on their interpreter")
    if not shutil.which(f"python{V}"):
        die(f"no python{V} on PATH after uv python install: pin a minor version such as 3.14; nothing wired")
    os.chdir(ws)
    print(f"wiring {ws}")
    links()
    claude_md = pathlib.Path("CLAUDE.md")
    if "@../agents/rules.md" not in (claude_md.read_text().splitlines() if claude_md.exists() else []):
        print(
            "  CLAUDE.md lacks the line @../agents/rules.md: add it, then choose 'Yes, allow external imports' at the next session start"
        )
    settings(V)
    print("done. Real files still owned by this workspace:")
    print("  CLAUDE.md, .claude/settings*.json,")
    print("  .claude/skills/{writing,manual-test}/SKILL.md, workspace-only skills,")
    print("  .claude/docs/{doc-rules,pr-workflow}.md, .claude/docs/README.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
