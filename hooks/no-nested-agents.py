#!/usr/bin/env -S uv run --script
"""PreToolUse guard on Agent: a subagent spawns no agent of its own (../rules.md, subagent briefing).

Claude Code sets `agent_id` only on a call made inside a subagent; a main session started with
`--agent <name>` carries `agent_type` alone, so it still spawns. Fails open.
"""

import json, sys


def main():
    data = json.load(sys.stdin)
    if not data.get("agent_id"):
        return 0
    print(
        "Refused: a subagent spawns no agent of its own (../agents/rules.md). Each nested spawn or fork "
        "re-pays the preamble or copies your whole context. Do the work yourself with your own tools, or "
        "report back that it needs splitting and name the parts, so the main session spawns them.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
