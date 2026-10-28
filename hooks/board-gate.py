#!/usr/bin/env -S uv run --script
"""Board gate: an Edit or Write inside a git tree whose branch carries a ticket id is refused while no board item
holds that id (as `id` or `jira`) at building, built or testing. The item is how work is registered; see skills/board/SKILL.md."""

import glob, json, os, re, subprocess, sys

TICKET = re.compile(r"\b([A-Z][A-Z0-9]+-\d+)\b")
OPEN = ("building", "built", "testing")


def tree_of(path):
    d = os.path.dirname(os.path.abspath(path))
    while d and d != os.path.dirname(d):
        if os.path.exists(os.path.join(d, ".git")):
            return d
        d = os.path.dirname(d)
    return None


def board_of(path):
    d = os.path.abspath(path)
    while d and d != os.path.dirname(d):
        b = os.path.join(d, ".workspace", "board")
        if os.path.isdir(b):
            return b
        d = os.path.dirname(d)
    return None


def meta(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        if f.readline().strip() != "---":
            return out
        for line in f:
            if line.strip() == "---":
                break
            k, sep, v = line.partition(":")
            if sep:
                out[k.strip()] = v.strip()
    return out


def main():
    data = json.load(sys.stdin)
    if data.get("hook_event_name") != "PreToolUse" or data.get("tool_name") not in ("Edit", "MultiEdit", "Write"):
        return 0
    path = data.get("tool_input", {}).get("file_path") or ""
    tree = tree_of(path)
    board = board_of(os.environ.get("CLAUDE_PROJECT_DIR") or path)
    if not tree or not board or tree.startswith(os.path.dirname(board)) and "/.wt/" not in tree + "/":
        return 0
    branch = subprocess.run(
        ["git", "-C", tree, "branch", "--show-current"], capture_output=True, text=True
    ).stdout.strip()
    m = TICKET.search(branch)
    if not m or m.group(1).endswith("-0"):
        return 0
    key = m.group(1)
    for item in glob.glob(os.path.join(board, "*", "*", "item.md")) + glob.glob(
        os.path.join(board, "*", "*", "*", "item.md")
    ):
        mt = meta(item)
        if key in (mt.get("id"), mt.get("jira")) and mt.get("status") in OPEN:
            return 0
    reason = (
        f"No board item holds {key} at building, built or testing, and this tree's branch is `{branch}`. Register the work first: "
        f"`uv run ../agents/skills/board/scripts/board.py add <topic> {key} --title … --jira {key} --status building` "
        f"(the `board` skill; for an epic key the block is `epic`, never the key), then repeat this edit."
    )
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
