#!/usr/bin/env python3.14
"""Refuses an Edit/MultiEdit/Write to a part file until the session has run `handbook find` and `handbook status`."""

import json
import os
import sys

sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "hook-kit", "hooks"))
from _common import shell_commands

HOW = (
    "Before you edit a part file, run from the workspace root `handbook find '<words>'` (again per synonym) and "
    "`handbook status`: they show what already covers the change and the external pieces no part brings, in both scopes. "
    "Then make the edit."
)


def in_part(path):
    d = os.path.dirname(os.path.realpath(path))
    while d != os.path.dirname(d):
        if os.path.basename(os.path.dirname(d)) == "parts" and os.path.isfile(os.path.join(d, "part.toml")):
            return True
        d = os.path.dirname(d)
    return False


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
                    for words, _ in shell_commands(str((b.get("input") or {}).get("command", ""))):
                        if os.path.basename(words[0]) == "handbook":
                            rest = iter(words[1:])
                            for w in rest:
                                if w == "--root":
                                    next(rest, None)
                                elif not w.startswith("-"):
                                    ran.add(w)
                                    break
    return ran


def main():
    data = json.load(sys.stdin)
    path = str((data.get("tool_input") or {}).get("file_path", ""))
    # a subagent's Bash calls land in its own transcript, and no subagent role edits the harness
    if not path or data.get("agent_id") or not in_part(path):
        return 0
    ran = handbook_calls(data.get("transcript_path") or "")
    missing = [c for c in ("find", "status") if ran is not None and c not in ran]
    if missing:
        print(
            f"lookup-gate: this session has not run {' or '.join(f'`handbook {c}`' for c in missing)}. {HOW}",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
