#!/usr/bin/env python3.14
"""Refuses a skill file that breaks the listing or a path rule: PreToolUse on Edit/MultiEdit/Write, PostToolUse on a Bash write; --all DIR... lints a tree."""

import json
import os
import re
import sys

from _common import command_started, touched

LIMIT = 700
MD = re.compile(r"\.md$")
SKILL_FILE = re.compile(r"/skills/[^/]+/.*\.md$")
RELATIVE = re.compile(r"(?:uv run|node|python3(?:\.\d+)?|sh|bash)\s+scripts/([\w./-]+)")
ROOT = re.compile(r".*/skills/[^/]+")
HOW = (
    f"A model-invoked skill's description stays under {LIMIT} characters: the job, the main triggers, the not-for. "
    'A command in a skill names its script by a path that works from any folder: `"$HOME"/workspace/agents/skills/<skill>/scripts/…` '
    "for a shared skill, `.claude/skills/<skill>/scripts/…` from the workspace root for a workspace skill."
)


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---(?:\n|$)", text, re.S)
    if not m:
        return None
    keys, last = {}, None
    for line in m.group(1).split("\n"):
        k = re.match(r"([\w-]+):\s*(.*)$", line)
        if k and not line.startswith((" ", "\t")):
            last = k.group(1)
            keys[last] = "" if k.group(2) in (">-", ">", "|", "|-") else k.group(2).strip("'\"")
        elif last:
            keys[last] = (keys[last] + " " + line.strip()).strip()
    return keys


def problems(path, text):
    if not SKILL_FILE.search(path):
        return []
    root = ROOT.match(path).group(0)
    found = [
        f"`{m.group(0)}` runs only from the skill folder"
        for m in RELATIVE.finditer(text)
        if os.path.isfile(os.path.join(root, "scripts", m.group(1)))
    ]
    if os.path.basename(path) == "SKILL.md":
        fm = frontmatter(text)
        if fm is None or not fm.get("name") or not fm.get("description"):
            found.append("no frontmatter with a `name` and a `description`")
        elif fm.get("disable-model-invocation") != "true" and len(fm["description"]) > LIMIT:
            found.append(f"the description is {len(fm['description'])} characters, over {LIMIT}")
    return found


def after_edit(ti):
    path = ti.get("file_path", "")
    if "content" in ti:
        return ti["content"]
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return None
    for e in ti.get("edits") or [ti]:
        old, new = e.get("old_string", ""), e.get("new_string", "")
        text = text.replace(old, new) if e.get("replace_all") else text.replace(old, new, 1)
    return text


def report(path, found):
    return f"{path}: {'; '.join(found)}. {HOW}"


def pre(data):
    ti = data.get("tool_input", {}) or {}
    path = ti.get("file_path", "")
    if not SKILL_FILE.search(path):
        return 0
    text = after_edit(ti)
    found = problems(path, text) if text is not None else []
    if found:
        print(report(path, found), file=sys.stderr)
        return 2
    return 0


def post(data):
    command = (data.get("tool_input", {}) or {}).get("command", "") or ""
    cwd = data.get("cwd") or os.getcwd()
    reasons = []
    started = command_started(data)
    for p in touched(
        command, cwd, os.environ.get("CLAUDE_PROJECT_DIR") or cwd, MD, lambda p: not SKILL_FILE.search(p), started
    ):
        found = problems(p, open(p, encoding="utf-8", errors="replace").read())
        if found:
            reasons.append(report(p, found))
    if reasons:
        print(json.dumps({"decision": "block", "reason": " ".join(reasons)}))
    return 0


def lint_all(roots):
    bad = 0
    for root in roots:
        for dp, dn, fn in os.walk(root, followlinks=True):
            dn[:] = [d for d in dn if d not in ("node_modules", "__pycache__", ".git")]
            for f in fn:
                p = os.path.join(dp, f)
                found = problems(p, open(p, encoding="utf-8", errors="replace").read()) if f.endswith(".md") else []
                if found:
                    bad = 1
                    print(f"{p}: {'; '.join(found)}")
    return bad


def main():
    if sys.argv[1:2] == ["--all"]:
        return lint_all(sys.argv[2:])
    data = json.load(sys.stdin)
    if data.get("hook_event_name") == "PostToolUse" or data.get("tool_name") == "Bash":
        return post(data)
    return pre(data)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
