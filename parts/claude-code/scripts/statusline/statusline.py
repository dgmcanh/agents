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
DAY, WEEK = 86400, 7 * 86400
# when use counts half toward the limits, from support.claude.com article 19096155; the status JSON never says so
HALF_RATE = ((1797879600, 1799020800),)
# that offer as Claude Code's own flag cache names it, undocumented: a renamed flag only costs the tags
OFFER_NOTICE = "Up to 2x usage until Jan 3, 4pm PT · Terms apply: clau.de/2x-terms"
RESET_GRANT, RESET_LAPSES = "full-reset-2612", 1798185540
# a 5-hour window holds about 5% of a week, so a bigger jump inside one is a limit reset and not an older reading
JUMP = 10


def countdown(reset, now):
    s = int(reset - now)
    if s <= 0:
        return "now"
    d, h, m = s // 86400, s % 86400 // 3600, s % 3600 // 60
    return f"{d}d{h}h" if d else f"{h}h{m}m" if h else f"{m}m"


def segment(label, pct, reset, now, forecast=None):
    """`label [bar] NN% reset` for one window, the bar coloured by use, or by its forecast with those cells faded."""
    if pct is None:
        return ""
    p = round(pct)
    fill = (p * 7 + 50) // 100
    colour, soft, out = 31 if p >= 90 else 33 if p >= 70 else 32, 0, ""
    if forecast:
        at_reset, empty_at = forecast
        colour = 31 if empty_at else 33 if at_reset > 100 else 32
        # a full bar means the week runs out, so a pace that lasts keeps its last cell empty
        soft = max((7 if at_reset > 100 else min((round(at_reset) * 7 + 50) // 100, 6)) - fill, 0)
        out = f" \033[31mout {time.strftime('%a %H:%M', time.localtime(empty_at))}{RESET}" if empty_at else ""
    bar = f"{'━' * fill}{DIM}{'━' * soft}{RESET}\033[2;90m{'━' * (7 - fill - soft)}"
    left = f" {countdown(reset, now)}" if reset else ""
    return f" {DIM}{label}{RESET} \033[{colour}m{bar}{RESET} {DIM}{p}%{left}{RESET}{out}"


def load(config):
    """The account's last saved limits, without any malformed value, {} when there are none."""
    try:
        d = json.loads((config / "state/rate-limits.json").read_text())
    except OSError, ValueError:
        return {}
    d = d if isinstance(d, dict) else {}
    return {k: v for k, v in d.items() if isinstance(v, (int, float)) or k == "account"}


def remember(saved, five, week, now):
    """The account's record after this reading, or `saved` itself when an idle session still holds an older one."""
    used, reset = week.get("used_percentage"), week.get("resets_at")
    held, held_reset = saved.get("seven_day"), saved.get("seven_resets_at")
    before, cleared = saved.get("seven_day_before"), saved.get("seven_day_cleared") or 0
    cleared_at = saved.get("cleared_at")
    if used is None or not reset:
        used, reset = held, held_reset
    elif held is not None and held_reset:
        window, held_window = five.get("resets_at") or 0, saved.get("five_resets_at") or 0
        lower_five = (five.get("used_percentage") or 0) < (saved.get("five_hour") or 0)
        if reset - held_reset < -DAY:
            if reset <= now:
                return saved
            # an earlier reset still to come is another account's week
            before, cleared, cleared_at = None, 0, None
        elif reset - held_reset >= DAY:
            before, cleared = held + cleared if reset - held_reset < 8 * DAY else None, 0
        elif 0 < window < held_window or (not window and used < held):
            return saved
        elif window in (0, held_window) and cleared and used - held >= JUMP:
            return saved
        elif window == held_window and 0 < held - used < JUMP:
            return saved
        elif window == held_window and used == held and lower_five:
            return saved
        elif held - used >= JUMP:
            cleared, cleared_at = cleared + held - used, now
    record = {"five_hour": five.get("used_percentage"), "five_resets_at": five.get("resets_at"), "seven_day": used}
    record |= {"seven_resets_at": reset, "seven_day_before": before, "seven_day_cleared": cleared}
    return record | {"cleared_at": cleared_at, "at": now}


def offers(settings, record, now):
    """The tags of the offers announced to the account, from the flags Claude Code caches in its .claude.json."""
    flags = settings.get("cachedFeatureFlags")
    flags = flags if isinstance(flags, dict) else {}
    notices, grant = flags.get("tengu_rate_limit_promo_notices"), flags.get("tengu_goofy_hippo")
    notices = [n.get("text") for n in notices if isinstance(n, dict)] if isinstance(notices, list) else []
    grant = grant.get("grantId") if isinstance(grant, dict) else None
    notices = {n for n in notices if isinstance(n, str) and n}
    grant = grant if isinstance(grant, str) and grant else None
    start, end = HALF_RATE[-1]
    tags = ["2x"] if OFFER_NOTICE in notices and start <= now < end else []
    if grant == RESET_GRANT and start <= now < RESET_LAPSES and (record.get("cleared_at") or 0) < start:
        tags.append("free reset")
    if notices - {OFFER_NOTICE} or grant not in (RESET_GRANT, None):
        tags.append("new offer")
    return tags


def metered(start, end):
    """Days from start to end as the limits count them, an offer's days at half."""
    halved = sum(max(min(end, b) - max(start, a), 0) for a, b in HALF_RATE)
    return (end - start - halved / 2) / DAY


def account_week(saved, now):
    """(reset, percent left, percent a day at the full rate) of an account's current week, None with no limits saved."""
    used, reset, before = saved.get("seven_day"), saved.get("seven_resets_at"), saved.get("seven_day_before")
    if used is None or not reset:
        return None
    burnt = used + (saved.get("seven_day_cleared") or 0)
    if reset <= now:
        weeks = (now - reset) // WEEK + 1
        used, burnt, before, reset = 0, 0, burnt if weeks == 1 else None, reset + weeks * WEEK
    start = reset - WEEK
    if before is None:
        start = min(start, now - DAY)
        return reset, 100 - used, burnt / metered(start, now)
    share = min(max((now - start) / WEEK, 0), 1)
    this_week = burnt / metered(start, now) * share if share else 0
    return reset, 100 - used, this_week + before / metered(start - WEEK, start) * (1 - share)


def empty_at(weeks, now):
    """When every account is empty at once at their summed pace, None when they last to the latest reset."""
    pace, end, weeks = sum(w[2] for w in weeks), max(w[0] for w in weeks), [list(w) for w in weeks]
    while now < end:
        weeks.sort()
        # stop at each start and end of an offer too, so one rate holds within a step
        step = min(t for t in (*(w[0] for w in weeks), *sum(HALF_RATE, ())) if t > now)
        need, have = pace * metered(now, step), sum(w[1] for w in weeks)
        if need > have:
            return now + have / need * (step - now)
        for w in weeks:
            taken = min(w[1], need)
            w[1] -= taken
            need -= taken
        now = step
        for w in weeks:
            if w[0] <= now:
                w[:2] = now + WEEK, 100
    return None


def forecast(config, saved, now):
    """(this account's percent at its reset, when all accounts are empty) at the current pace."""
    mine = account_week(saved, now)
    if not mine:
        return None
    weeks = [mine]
    home = pathlib.Path.home()
    for other in [home / ".claude", *home.glob(".claude-*")]:
        try:
            disabled = int((other / "disabled-until").read_text()) > now
        except OSError, ValueError:
            disabled = False
        if other.resolve() != config.resolve() and not disabled and (week := account_week(load(other), now)):
            weeks.append(week)
    reset, left, pace = mine
    return 100 - left + pace * metered(now, reset), empty_at(weeks, now)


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
    # the account of the active config dir: ~/.claude's lives at ~/.claude.json
    account_file = (
        config / ".claude.json" if "CLAUDE_CONFIG_DIR" in os.environ else pathlib.Path.home() / ".claude.json"
    )
    try:
        settings = json.loads(account_file.read_text())
    except OSError, ValueError:
        settings = {}
    account = settings.get("oauthAccount") or {}
    saved, signed_in = load(config), account.get("accountUuid")
    if signed_in and saved.get("account") not in (None, signed_in):
        saved = {}
    record = remember(saved, five, week, now)
    if five_pct is not None and record is not saved:
        state = config / "state/rate-limits.json"
        state.parent.mkdir(parents=True, exist_ok=True)
        # one temp file per process: sessions refresh at the same moment
        tmp = state.with_suffix(f".json.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(record | {"account": signed_in or saved.get("account")}) + "\n")
        tmp.replace(state)
    if five_pct is not None or week_pct is not None:
        out.append(f" {DIM}|{RESET}")
        out.append(segment("5h", five_pct, five.get("resets_at"), now))
    if week_pct is not None:
        out.append(segment("7d", record["seven_day"], record["seven_resets_at"], now, forecast(config, record, now)))
        if tags := offers(settings, record, now):
            out.append(f" \033[36m{' · '.join(tags)}{RESET}")
    if account.get("emailAddress"):
        out.append(f" {DIM}| {account['emailAddress']} ({account.get('organizationName') or 'personal'}){RESET}")
    sys.stdout.write("".join(out))


if __name__ == "__main__":
    main()
