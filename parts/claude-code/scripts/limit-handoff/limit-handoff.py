#!/usr/bin/env python3.14
"""StopFailure hook on `rate_limit`: at a plan usage limit, block the account until the limit resets, so claude-account
picks the other one, and, in a session `cc` started, leave the session id for `cc` to resume while the limit holds."""

import json
import os
import pathlib
import sys
import time

WINDOWS = {"five_hour": ("five_resets_at", 5 * 3600), "seven_day": ("seven_resets_at", 7 * 86400)}


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    if not isinstance(event, dict):
        return
    try:
        d = json.loads((config() / "state/rate-limits.json").read_text())
    except OSError, ValueError:
        d = {}
    if not isinstance(d, dict):
        d = {}
    text = (event.get("last_assistant_message") or "").lower()
    now = int(time.time())
    full = [k for k, (at, _) in WINDOWS.items() if (d.get(k) or 0) >= 100 and (d.get(at) or 0) > now]
    # a 429 throttle shares the rate_limit matcher; only a plan limit names its window or shows in the limits
    if "session limit" in text or "5-hour limit" in text:
        hit = "five_hour"
    elif "limit" in text and "hit your" in text:
        hit = "seven_day"
    elif full:
        hit = full[0]
    else:
        return
    at, span = WINDOWS[hit]
    until = d.get(at) if (d.get(at) or 0) > now else now + span
    # its own file: the status line rewrites rate-limits.json, and a model limit never shows there
    block = config() / "state/limit-until"
    try:
        until = max(until, int(block.read_text().strip()))
    except OSError, ValueError:
        pass
    block.parent.mkdir(parents=True, exist_ok=True)
    block.write_text(f"{until}\n")
    if (token := os.environ.get("CC_HANDOFF")) and event.get("session_id"):
        handoff = pathlib.Path.home() / ".claude/handoff"
        handoff.mkdir(parents=True, exist_ok=True)
        # shortcut: a session that dodged a model limit by switching model still resumes if it exits within 5 h
        (handoff / token).write_text(f"{event['session_id']} {min(until, now + 5 * 3600)}\n")


def config():
    return pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude")


if __name__ == "__main__":
    main()
