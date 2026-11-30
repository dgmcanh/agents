#!/usr/bin/env -S uv run --script
"""Guard for the comment cap: refuses a comment block over two lines, or one very long comment line.

PreToolUse on Edit/MultiEdit/Write refuses before the write lands, and states the cap once per session
on the first code-file Read. PostToolUse on Bash re-reads every code file the command named and touched
and blocks on the comment blocks that write added, so a heredoc or a script is not a way round it.
Fails open on any internal error: a bug here must never wedge a session.
"""

import json, os, re, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import CODE, added_lines, command_started, generated, in_scope, is_comment, is_script_metadata, touched  # noqa: E402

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
    out, run, start, in_block = [], [], 0, False
    lines = text.splitlines()
    for n, raw in enumerate(lines + [""], 1):
        line = raw.strip()
        commented, in_block = is_comment(line, in_block, path) if n <= len(lines) else (False, False)
        if commented:
            if not run:
                start = n
            run.append(line)
            continue
        if run and not is_tag_block(run) and not is_script_metadata(run):
            content = sum(1 for l in run if l not in DELIMITERS)
            out.append((start, start + len(run) - 1, content, max(len(l) for l in run)))
        run = []
    return out


def offences(text, only_lines=None, path=None):
    """[(line, message)] for each block over the cap, limited to blocks touching only_lines."""
    found = []
    for first, last, size, widest in blocks(text, path):
        if only_lines is not None and not only_lines.intersection(range(first, last + 1)):
            continue
        if size > LIMIT:
            found.append((first, f"a comment block of {size} lines"))
        elif widest > WIDTH:
            found.append((first, f"a comment line of {widest} characters"))
    return found


HOW = (
    f"The cap is {LIMIT} lines of prose, each under {WIDTH} characters; a delimiter on its own line "
    f"(`/**`, `*/`) does not count. A function or class comment is a `/** */` block with the delimiters "
    f"on their own lines; elsewhere `/** one line */` or `//` lines. Name the gotcha in "
    f"one line, or delete the comment and let the code say it; reasoning goes in the doc or the pull "
    f"request."
)
WHEN = (
    "A comment earns its place on a hard block, an edge case or a gotcha — never to restate the code, never on every "
    "function. The usual shapes: one short line over a function saying what it answers (`// state labels, off the flow "
    "definition`), one short line on a prop whose name does not say enough (`label // in English`). No comment inside an "
    "argument object, an options literal or a call's params — hoist the value to a named variable or drop the comment. "
    "No tool or plugin name as a prefix (no `ponytail:`). A comment-heavy file is not a licence: match its naming and "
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
    written = [ti.get("content", ""), ti.get("new_string", "")]
    written += [e.get("new_string", "") for e in (ti.get("edits") or [])]
    found = [o for t in written if t for o in offences(t, path=path)]
    if found:
        tail = "Keeping a pre-existing block you are not changing is fine — re-send the edit so it sits outside new_string."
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
            text = open(p, encoding="utf-8", errors="replace").read()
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
