#!/usr/bin/env -S uv run --script
"""PreToolUse guard on Agent: a subagent runs only external research, a test pass or a review (../rules.md).

Refuses the agent types built for local search, planning or building, every fork, and a named spawn. Fails open.
"""

import json, sys

REFUSED = {
    "Explore",
    "Plan",
    "fork",
    "developer",
    "architect",
    "caveman:cavecrew-builder",
    "caveman:cavecrew-investigator",
}
RULE = (
    "A subagent runs only external research (`researcher`), a test pass (`tester`) or a review (`reviewer`), "
    "fresh and unnamed (../agents/rules.md). Read local code and docs, plan, design and build in this session."
)


def main():
    i = json.load(sys.stdin).get("tool_input") or {}
    kind = i.get("subagent_type") or ""
    if kind in REFUSED:
        why = f"subagent_type '{kind}'." + (
            " A fork shares the blind spots a test or a review exists to catch." if kind == "fork" else ""
        )
    elif i.get("name") or i.get("team_name"):
        why = "a named spawn. With agent teams on, a name launches a teammate instead of a subagent; spawn it without `name`."
    else:
        return 0
    print(f"Refused: {why} {RULE}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
