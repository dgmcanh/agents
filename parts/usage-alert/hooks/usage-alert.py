#!/usr/bin/env python3
"""Reminds a session to park once weekly usage reaches the level it opted into; silent for every other session.

`usage-alert.py set <percent>` opts the calling session in and `usage-alert.py clear` opts it out, the session
being `CLAUDE_CODE_SESSION_ID`, which Claude Code sets for its Bash calls. A subagent hears nothing.
As a PostToolUse hook it reads the statusline's last-seen limits, `<config dir>/state/rate-limits.json`.
Fails open on any internal error.
"""

import json, os, sys

STATE = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"), "state")


def opt_in_path(session_id):
    return os.path.join(STATE, "usage-alert", "".join(c for c in session_id if c.isalnum() or c == "-") + ".json")


def hook(data):
    if data.get("agent_id"):
        return
    path = opt_in_path(data.get("session_id") or "")
    if not os.path.isfile(path):
        return
    opt = json.load(open(path))
    used = json.load(open(os.path.join(STATE, "rate-limits.json"))).get("seven_day")
    if used is None or used < opt["seven_day"]:
        return
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": (
        f"Weekly usage is {used:g}%, at or past the {opt['seven_day']:g}% this session was asked to park at. "
        "Finish the step in hand, then park by the `park` skill and report; take no new item."
    )}}))


def main(argv):
    session = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if len(argv) == 3 and argv[1] == "set" and session:
        os.makedirs(os.path.dirname(opt_in_path(session)), exist_ok=True)
        json.dump({"seven_day": float(argv[2])}, open(opt_in_path(session), "w"))
        print(f"usage alert set at {float(argv[2]):g}% weekly for session {session}")
    elif len(argv) == 2 and argv[1] == "clear" and session:
        if os.path.isfile(opt_in_path(session)):
            os.remove(opt_in_path(session))
        print(f"usage alert cleared for session {session}")
    elif len(argv) > 1:
        sys.exit("usage-alert.py set <percent> | clear, from a Claude Code Bash call (needs CLAUDE_CODE_SESSION_ID)")
    else:
        hook(json.load(sys.stdin))


if __name__ == "__main__":
    try:
        main(sys.argv)
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
