#!/usr/bin/env python3.14
"""Refuses a skill file that breaks the listing or a path rule: PreToolUse on Edit/MultiEdit/Write, PostToolUse on a Bash write; --all DIR... lints a tree."""

import json
import os
import re
import sys

sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "hook-kit", "hooks"))
from _common import command_started, touched

LIMIT = 700
BLOCK = re.compile(r"[>|][+-]?\d?[+-]?")
MD = re.compile(r"\.md$")
SKILL_FILE = re.compile(r"/skills/[^/]+/.*\.md$")
RELATIVE = re.compile(r"(?:uv run|node|python3(?:\.\d+)?|sh|bash)\s+scripts/([\w./-]+)")
ROOT = re.compile(r".*/skills/[^/]+")
HOW = (
    f"A model-invoked skill's description stays under {LIMIT} characters: the job, the main triggers, the not-for. "
    "A command in a skill names its script by its part's path: `.claude/parts/<part>/skills/<skill>/scripts/…` "
    'from the workspace root, `"$HOME"/.claude/parts/<part>/…` for a part of the user scope.'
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
            keys[last] = "" if BLOCK.fullmatch(re.sub(r"\s+#.*$", "", k.group(2)).strip()) else k.group(2).strip("'\"")
        elif last:
            keys[last] = (keys[last] + " " + line.strip()).strip()
    return keys


def problems(path, text, read=False):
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
        else:
            if not read and ("<" in fm["description"] or ">" in fm["description"]):
                found.append("an angle bracket in the description")
            limit = 1024 if fm.get("disable-model-invocation") == "true" else LIMIT
            if len(fm["description"]) > limit and not (read and limit == 1024):
                found.append(f"the description is {len(fm['description'])} characters, over {limit}")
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
    # a Read keeps only the older checks, so a file the new ones fault can still be opened and fixed
    found = problems(path, text, data.get("tool_name") == "Read") if text is not None else []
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
    bad = 0 if roots else 2
    for root in roots:
        if not os.path.isdir(root):
            print(f"{root}: not a folder", file=sys.stderr)
            bad = 2
        for dp, dn, fn in os.walk(root, followlinks=True):
            dn[:] = [d for d in dn if d not in ("node_modules", "__pycache__", ".git")]
            for f in fn:
                p = os.path.abspath(os.path.join(dp, f))
                found = problems(p, open(p, encoding="utf-8", errors="replace").read()) if f.endswith(".md") else []
                if found:
                    bad = bad or 1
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
