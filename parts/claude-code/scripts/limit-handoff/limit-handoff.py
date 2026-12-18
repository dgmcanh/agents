#!/usr/bin/env python3.14
"""StopFailure hook on `rate_limit`: at a plan usage limit, mark the window full in the account's last seen limits, so
claude-account picks the other account, and, in a session `cc` started, leave the session id for `cc` to resume."""

import json
import os
import pathlib
import sys
import time

WINDOWS = {"five_hour": ("five_resets_at", 5 * 3600), "seven_day": ("seven_resets_at", 7 * 86400)}


def main():
    event = json.load(sys.stdin)
    text = (event.get("last_assistant_message") or "").lower()
    config = pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude")
    state = config / "state/rate-limits.json"
    now = int(time.time())
    try:
        d = json.loads(state.read_text())
    except OSError, ValueError:
        d = {}
    seen_full = any((d.get(k) or 0) >= 100 and (d.get(at) or 0) > now for k, (at, _) in WINDOWS.items())
    # a 429 throttle shares the rate_limit matcher; only a plan limit names its window or shows in the limits
    if "session limit" in text:
        hit = "five_hour"
    elif "limit" in text and "hit your" in text:
        hit = "seven_day"
    elif seen_full:
        hit = None
    else:
        return
    if hit:
        at, span = WINDOWS[hit]
        d |= {hit: 100, at: d.get(at) if (d.get(at) or 0) > now else now + span, "at": now}
        state.parent.mkdir(parents=True, exist_ok=True)
        tmp = state.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(d) + "\n")
        tmp.replace(state)
    if (token := os.environ.get("CC_HANDOFF")) and event.get("session_id"):
        handoff = pathlib.Path.home() / ".claude/handoff"
        handoff.mkdir(parents=True, exist_ok=True)
        (handoff / token).write_text(event["session_id"] + "\n")


if __name__ == "__main__":
    main()
