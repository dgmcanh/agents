#!/usr/bin/env -S uv run --script
"""Guard for the comment cap: refuses a comment block over two lines, or one very long comment line.

PreToolUse on Edit/MultiEdit/Write refuses before the write lands, and states the cap once per session
on the first code-file Read. PostToolUse on Bash re-reads every code file the command named and touched
and blocks on the comment blocks that write added, so a heredoc or a script is not a way round it.
Fails open on any internal error: a bug here must never wedge a session.
"""

import json, os, re, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "hook-kit", "hooks"))
from _common import (
    CODE,
    added_lines,
    command_started,
    generated,
    git_lines,
    in_scope,
    is_comment,
    is_script_metadata,
    touched,
)  # noqa: E402

LIMIT = 2
# One line can carry a paragraph, so cap its width too. Generous: a real one-liner fits.
WIDTH = 160
MARKER = re.compile(r"^[/*#\-\s]+")
# A delimiter on its own line is not content, so a `/**` block with up to 2 prose lines passes.
DELIMITERS = {"/**", "/*", "*/", "*"}
SKIP_PARTS = ("node_modules", ".git", "dist", "build", "vendor")


def is_tag_block(lines):
    """A block whose content is only @tags — a machine-read header, not prose."""
    body = [MARKER.sub("", l).strip() for l in lines]
    body = [l for l in body if l and l != "*/"]
    return bool(body) and all(l.startswith("@") for l in body)


def blocks(text, path=None):
    """[(first line, last line, content lines, widest line)] of every comment run that is prose."""
    out, run, start, end, in_block = [], [], 0, 0, False
    for n, raw in [*git_lines(text), (None, None)]:
        line = (raw or "").strip()
        commented, in_block = is_comment(line, in_block, path) if n else (False, False)
        if commented:
            if not run:
                start = n
            run.append(line)
            end = n
            continue
        if run and not is_tag_block(run) and not is_script_metadata(run):
            content = sum(1 for l in run if l not in DELIMITERS)
            out.append((start, end, content, max(len(l) for l in run)))
        run = []
    return out


def offences(text, only_lines=None, path=None, before=""):
    """[(line, message)] for each block over the cap, limited to blocks touching only_lines.
    A block that `before` (the replaced text, or its blocks) held at that size or more is kept, not added."""
    found = []
    spare = blocks(before, path) if isinstance(before, str) else list(before)
    spare.sort(key=lambda b: (b[2], b[3]))
    for first, last, size, widest in sorted(blocks(text, path), key=lambda b: (-b[2], -b[3])):
        if only_lines is not None and not only_lines.intersection(range(first, last + 1)):
            continue
        if size > LIMIT or widest > WIDTH:
            match = next(
                (b for b in spare if (size <= LIMIT or b[2] >= size) and (widest <= WIDTH or b[3] >= widest)), None
            )
            if match:
                spare.remove(match)
                continue
        if size > LIMIT:
            found.append((first, f"a comment block of {size} lines"))
        elif widest > WIDTH:
            found.append((first, f"a comment line of {widest} characters"))
    return sorted(found)


HOW = (
    f"The cap is {LIMIT} lines of prose, each under {WIDTH} characters; a delimiter on its own line "
    f"(`/**`, `*/`) does not count. A function or class comment is a `/** */` block with the delimiters "
    f"on their own lines; elsewhere `/** one line */` or `//` lines. Name the gotcha in "
    f"one line, or delete the comment and let the code say it; reasoning goes in the pull request, a ruling "
    f"in the decision log, neither in a spec."
)
WHEN = (
    "A comment earns its place on a hard block, an edge case or a gotcha — never to restate the code, never on every "
    "function. The usual shapes: one short line over a function saying what it answers (`// state labels, off the flow "
    "definition`), one short line on a prop whose name does not say enough (`label // in English`). No comment inside an "
    "argument object, an options literal or a call's params — hoist the value to a named variable or drop the comment. "
    "No tool or plugin name as a prefix. A comment-heavy file is not a licence: match its naming and "
    "idiom, never its comment density, and leave its comments alone."
)
REMINDER = "Comment cap in this workspace, enforced on every code write, Bash included. " + HOW + " " + WHEN


def refusal(path, found, tail):
    shown = "; ".join(f"line {n}: {what}" for n, what in found[:6])
    return f"{path}: refused — {shown}. {HOW} {tail}"


def remind_once(session_id):
    marker = os.path.join(tempfile.gettempdir(), "claude-comment-cap-%s" % re.sub(r"\W", "", session_id))
    if os.path.exists(marker):
        return
    open(marker, "w").close()
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": REMINDER}}))


def skip(path):
    parts = path.replace("\\", "/").split("/")
    return not CODE.search(path) or not in_scope(path) or any(p in SKIP_PARTS or p.startswith("dist-") for p in parts)


def pre(data):
    ti = data.get("tool_input", {}) or {}
    path = ti.get("file_path", "")
    if skip(path):
        return 0
    try:
        disk = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        disk = None
    edits = [ti] if "new_string" in ti else []
    edits += [e for e in (ti.get("edits") or []) if isinstance(e, dict)]
    found = []
    if ti.get("content"):
        found += offences(ti["content"], path=path, before=disk or "")
    for e in edits:
        new, old = e.get("new_string") or "", e.get("old_string") or ""
        at = disk.find(old) if disk is not None and old else -1
        if at < 0:
            found += offences(new, path=path, before=old)
            continue
        # judge the edit on the file it leaves, so a block it grows through part of it is seen whole
        head = disk[:at].count("\n") + 1
        after = disk[:at] + new + disk[at + len(old) :]
        was = set(range(head, head + old.count("\n") + 1))
        now = set(range(head, head + new.count("\n") + 1))
        found += offences(
            after, only_lines=now, path=path, before=[b for b in blocks(disk, path) if was & set(range(b[0], b[1] + 1))]
        )
        disk = after
    if found:
        tail = (
            "An existing block may be edited at its length or shorter; a block that grows or is new must meet the cap."
        )
        print(refusal(path, found, tail), file=sys.stderr)
        return 2
    remind_once(data.get("session_id", ""))
    return 0


def post(data):
    command = (data.get("tool_input", {}) or {}).get("command", "") or ""
    cwd = data.get("cwd") or os.getcwd()
    project = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    reasons = []
    for p in touched(command, cwd, project, CODE, skip, command_started(data)):
        try:
            text = open(p, encoding="utf-8", errors="replace", newline="").read()  # a lone \r stays, as git keeps it
        except OSError:
            continue
        if generated(p, text):
            continue
        found = offences(text, added_lines(p), p)
        if found:
            reasons.append(refusal(os.path.relpath(p, project), found, "Fix those blocks now, before anything else."))
    if reasons:
        print(json.dumps({"decision": "block", "reason": " ".join(reasons)}))
    return 0


def main():
    data = json.load(sys.stdin)
    if data.get("hook_event_name") == "PostToolUse" or data.get("tool_name") == "Bash":
        return post(data)
    return pre(data)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
