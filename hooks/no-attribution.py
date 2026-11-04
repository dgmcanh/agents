#!/usr/bin/env -S uv run --script
"""Guard for the rule-writing ban "never who asked or when": no `(<person>, <date>)` tag in a rule file.

PreToolUse refuses a Write or Edit that adds the tag to a rule file. PostToolUse on Bash re-reads every rule
file the command touched and blocks on the lines it added. Fails open on any internal error.
"""

import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import added_lines, in_scope, touched  # noqa: E402

TAG = re.compile(r"\((?:[A-Z][a-z]+(?: [A-Z][a-z]+)?|the user|user), \d{4}-\d{2}-\d{2}\)")
RULE_NAMES = {"CLAUDE.md", "AGENTS.md", "SKILL.md", "rules.md", "doc-rules.md"}
RULE_DIRS = ("/.claude/docs/", "/.claude/skills/", "/agents/skills/", "/agents/docs/")
SKIP_PARTS = ("artifacts", "node_modules", ".git", "draft")
RULE = (
    "A rule never says who asked for it or when: no `(<person>, <date>)` tag. Delete the tag and keep "
    "the instruction, e.g. `**Compact the code**: once fixes have landed, ...`."
)


def skip(path):
    p = os.path.abspath(path).replace("\\", "/")
    if not in_scope(p) or not p.endswith(".md"):
        return True
    if any(part in SKIP_PARTS or part.startswith("draft-") for part in p.split("/")):
        return True
    return os.path.basename(p) not in RULE_NAMES and not any(d in p for d in RULE_DIRS)


def hits(text, only_lines=None):
    return [
        (n, m.group(0))
        for n, line in enumerate(text.splitlines(), 1)
        if only_lines is None or n in only_lines
        for m in TAG.finditer(line)
    ]


def refusal(path, found, how):
    shown = "; ".join(f"line {n}: `{t}`" for n, t in found[:6])
    return f"{path}: refused, it tags a rule with who and when ({shown}). {RULE} {how}"


def pre(data):
    ti = data.get("tool_input", {}) or {}
    path = ti.get("file_path", "")
    if not path or skip(path):
        return 0
    written = [ti.get("content", ""), ti.get("new_string", "")]
    written += [e.get("new_string", "") for e in (ti.get("edits") or [])]
    found = [h for t in written if t for h in hits(t)]
    if found:
        print(refusal(path, found, "Re-send the write without the tag."), file=sys.stderr)
        return 2
    return 0


def post(data):
    ti = data.get("tool_input", {}) or {}
    cwd = data.get("cwd") or os.getcwd()
    project = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    reasons = []
    for p in touched(ti.get("command", "") or "", cwd, project, re.compile(r"\.md$"), skip):
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        found = hits(text, added_lines(p))
        if found:
            reasons.append(refusal(os.path.relpath(p, project), found, "Remove those tags now."))
    if reasons:
        print(json.dumps({"decision": "block", "reason": " ".join(reasons)}))
    return 0


def main():
    data = json.load(sys.stdin)
    if data.get("hook_event_name") == "PostToolUse":
        return post(data)
    if data.get("tool_name") in ("Write", "Edit", "MultiEdit"):
        return pre(data)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
