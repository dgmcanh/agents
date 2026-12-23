#!/usr/bin/env python3.14
"""Refuses an Edit/MultiEdit/Write to a part file until the session has run `handbook find` and `handbook status`;
PostToolUse on Read and Bash says so once, when the session first opens a part's source."""

import json
import os
import re
import sys
import tempfile

sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "hook-kit", "hooks"))
from _common import shell_commands

HOW = (
    "Before you edit a part file, run from the workspace root `handbook find '<words>'` (again per synonym) and "
    "`handbook status`: they show what already covers the change and the external pieces no part brings, in both scopes. "
    "Link or extend what already does the job, never write it again beside it. Then make the edit."
)


def in_part(path):
    d = os.path.dirname(os.path.realpath(path))
    while d != os.path.dirname(d):
        if os.path.basename(os.path.dirname(d)) == "parts" and os.path.isfile(os.path.join(d, "part.toml")):
            return True
        d = os.path.dirname(d)
    return False


def opens_source(data):
    """True when a finished Read or Bash call names a part's own file or folder, not a scope's link to it."""
    ti, cwd = data.get("tool_input") or {}, data.get("cwd") or os.getcwd()
    command = str(ti.get("command", ""))
    named = [str(ti.get("file_path", ""))] + re.findall(r"[\w./~-]+", command)
    folders = re.findall(r"(?:\bcd|\s-C)\s+([\w./~-]+)", command)
    bases = {cwd, *(os.path.join(cwd, os.path.expanduser(d)) for d in folders)}
    paths = {os.path.normpath(os.path.join(b, os.path.expanduser(n))) for b in bases for n in named if n}
    return any("/parts/" in p and os.path.realpath(p) == p and in_part(os.path.join(p, "_")) for p in paths)


def handbook_subcommands(command):
    ran = set()
    for words, _ in shell_commands(command):
        if os.path.basename(words[0]) == "handbook":
            rest = iter(words[1:])
            for w in rest:
                if w == "--root":
                    next(rest, None)
                elif not w.startswith("-"):
                    ran.add(w)
                    break
    return ran


def handbook_calls(path):
    """The Handbook subcommands this session's Bash calls ran, or None when the transcript cannot be read."""
    try:
        f = open(path, errors="replace")
    except OSError:
        return None
    ran = set()
    with f:
        for line in f:
            if "handbook" not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            for b in d.get("message", {}).get("content") or [] if d.get("type") == "assistant" else []:
                if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Bash":
                    ran |= handbook_subcommands(str((b.get("input") or {}).get("command", "")))
    return ran


def missing(data):
    ran = handbook_calls(data.get("transcript_path") or "")
    return [c for c in ("find", "status") if ran is not None and c not in ran]


def note(data):
    marker = os.path.join(
        tempfile.gettempdir(), "claude-lookup-gate-%s" % re.sub(r"\W", "", data.get("session_id", ""))
    )
    if os.path.exists(marker) or not opens_source(data):
        return
    try:
        open(marker, "x").close()
    except FileExistsError:
        return
    # the transcript may not hold the call that just finished
    just_ran = handbook_subcommands(str((data.get("tool_input") or {}).get("command", "")))
    left = [c for c in missing(data) if c not in just_ran]
    if left:
        text = (
            "This is a part's source. An edit of any part file is refused in this session until it has run "
            f"{' and '.join(f'`handbook {c}`' for c in left)}, so every edit of a batch sent before that is lost. {HOW}"
        )
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}))


def main():
    data = json.load(sys.stdin)
    # a subagent's Bash calls land in its own transcript, and no subagent role edits the harness
    if data.get("agent_id"):
        return 0
    if data.get("hook_event_name") == "PostToolUse":
        note(data)
        return 0
    path = str((data.get("tool_input") or {}).get("file_path", ""))
    if not path or not in_part(path):
        return 0
    left = missing(data)
    if left:
        print(
            f"lookup-gate: this session has not run {' or '.join(f'`handbook {c}`' for c in left)}. {HOW}",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
