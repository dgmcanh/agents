#!/usr/bin/env -S uv run --script
"""States the UI rules on a session's first UI-file edit: PreToolUse on Edit/MultiEdit/Write, PostToolUse on a Bash write."""

import json, os, re, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "core", "hooks"))
from _common import command_started, touched

UI = re.compile(r"\.(tsx|jsx|css|scss|vue|svelte|html)$")
RULES = (
    "This is a UI change. Load the `ui-check` skill now, before the edit: its task rule, its composition rule and its "
    "transition rule hold while you build, and its pass runs before you hand back any change a person will look at — a "
    "component, a page, a style, a transition. A new screen, or a change to a task's steps, is built from its task table "
    "and walked by a fresh agent before hand-back (the skill's `references/usability.md`). "
    "Load the `frontend-design` skill before a new screen or page whose look no spec fixes. A copy fix needs neither. "
    "Where a project's spec fixes the look, the spec wins."
)


def ui_paths(data):
    ti = data.get("tool_input") or {}
    if data.get("tool_name") == "Read":
        return []
    if data.get("tool_name") == "Bash":
        cwd = data.get("cwd") or os.getcwd()
        project = os.environ.get("CLAUDE_PROJECT_DIR", cwd)
        # board.py rewrites the workspace-root board.html on every board write, so its fresh mtime is no UI edit
        page = os.path.realpath(os.path.join(project, "board.html"))
        return touched(
            ti.get("command", ""), cwd, project, UI, lambda p: os.path.realpath(p) == page, command_started(data)
        )
    path = ti.get("file_path") or ""
    return [path] if UI.search(path) else []


def main():
    data = json.load(sys.stdin)
    # a subagent shares the session id, so its edit must not use up the main session's statement
    if data.get("agent_id") or not ui_paths(data):
        return 0
    marker = os.path.join(tempfile.gettempdir(), "claude-ui-rules-%s" % re.sub(r"\W", "", data.get("session_id", "")))
    if os.path.exists(marker):
        return 0
    open(marker, "w").close()
    event = "PostToolUse" if data.get("hook_event_name") == "PostToolUse" else "PreToolUse"
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": RULES}}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
