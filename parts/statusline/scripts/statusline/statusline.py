#!/usr/bin/env python3.14
"""Claude Code status line: the model, the context left, the 5-hour and weekly usage limits, and the signed-in account.

Reads Claude Code's status JSON on stdin. Runs on python3.14 directly, standard library only, since it runs on every refresh.
It also saves the last seen limits per account to <config dir>/state/rate-limits.json, which claude-account reads.
"""

import json
import os
import pathlib
import sys
import time

DIM, RESET = "\033[2m", "\033[0m"


def countdown(reset, now):
    s = int(reset - now)
    if s <= 0:
        return "now"
    d, h, m = s // 86400, s % 86400 // 3600, s % 3600 // 60
    return f"{d}d{h}h" if d else f"{h}h{m}m" if h else f"{m}m"


def segment(label, pct, reset, now):
    """`label [bar] NN% reset` for one window, the bar coloured by use."""
    if pct is None:
        return ""
    p = round(pct)
    fill = (p * 5 + 50) // 100
    bar = "━" * fill + "─" * (5 - fill)
    colour = 31 if p >= 90 else 33 if p >= 70 else 32
    left = f" {countdown(reset, now)}" if reset else ""
    return f" {DIM}{label}{RESET} \033[{colour}m{bar}{RESET} {DIM}{p}%{left}{RESET}"


def main():
    data = json.loads(sys.stdin.read() or "{}")
    now = int(time.time())
    out = []
    model = (data.get("model") or {}).get("display_name")
    if model:
        out.append(f"{DIM}{model}{RESET}")
    ctx = data.get("context_window") or {}
    size = ctx.get("context_window_size")
    if ctx.get("used_percentage") is not None and size:
        # used_percentage counts against the auto-compact window since 2.1.336, so both figures use the full window
        used = ctx.get("total_input_tokens") or 0
        segment_ctx = segment("ctx", used * 100 / size, None, now)
        out.append(f" {DIM}|{RESET}{segment_ctx} {DIM}({(size - used) // 1000}k left){RESET}")
    limits = data.get("rate_limits") or {}
    five, week = limits.get("five_hour") or {}, limits.get("seven_day") or {}
    five_pct, week_pct = five.get("used_percentage"), week.get("used_percentage")
    config = pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude")
    if five_pct is not None:
        state = config / "state/rate-limits.json"
        state.parent.mkdir(parents=True, exist_ok=True)
        record = {"five_hour": five_pct, "five_resets_at": five.get("resets_at"), "seven_day": week_pct}
        record |= {"seven_resets_at": week.get("resets_at"), "at": now}
        tmp = state.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(record) + "\n")
        tmp.replace(state)
    if five_pct is not None or week_pct is not None:
        out.append(f" {DIM}|{RESET}")
        out.append(segment("5h", five_pct, five.get("resets_at"), now))
        out.append(segment("7d", week_pct, week.get("resets_at"), now))
    # the account of the active config dir: ~/.claude's lives at ~/.claude.json
    account_file = (
        config / ".claude.json" if "CLAUDE_CONFIG_DIR" in os.environ else pathlib.Path.home() / ".claude.json"
    )
    try:
        account = json.loads(account_file.read_text()).get("oauthAccount") or {}
    except OSError, ValueError:
        account = {}
    if account.get("emailAddress"):
        out.append(f" {DIM}| {account['emailAddress']} ({account.get('organizationName') or 'personal'}){RESET}")
    sys.stdout.write("".join(out))


if __name__ == "__main__":
    main()
