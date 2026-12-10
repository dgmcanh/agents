---
type: How-To
---
# Statusline usage-limits widget

This page is a setup guide for adding a usage widget to the Claude Code statusline: it shows the model, the remaining context of the current session, and your 5-hour and 7-day subscription usage, each as a colored bar with a percentage (and, for the limit windows, a countdown to reset). Follow it to reproduce the exact setup.

## What it looks like

Once data is present the bar reads:

```
Opus 5 (1M context) | ctx ━──── 24% (763k left) | 5h ━──── 19% 3h54m  7d ━──── 20% 6d0h
```

- `ctx` = context window of the current session, `5h` = the 5-hour rolling window, `7d` = the 7-day (weekly) window.
- Bar is 5 cells: heavy `━` = used, light `─` = remaining (a mid-cell, low-height look).
- Bar color: green under 70 percent, yellow at 70 or more, red at 90 or more.
- The percentage is always the **used** share, so the context bar fills up as the session grows. `(763k left)` is the remaining tokens in thousands, rounded down.
- Trailing token on `5h` / `7d` is the countdown to when that window resets (`3d4h` / `2h13m` / `5m` / `now`).

Before the first API response of a session there is no limit data, so the `| 5h ... 7d ...` segment is hidden and only the model (plus context, once counted) shows.

## Where the data comes from

Claude Code pipes a JSON object to the statusline command on stdin. The relevant fields:

```json
"context_window": {
  "total_input_tokens": 70874,
  "total_output_tokens": 139,
  "context_window_size": 1000000,
  "current_usage": {
    "input_tokens": 2,
    "output_tokens": 139,
    "cache_creation_input_tokens": 487,
    "cache_read_input_tokens": 70385
  },
  "used_percentage": 7,
  "remaining_percentage": 93
},
"rate_limits": {
  "five_hour": { "used_percentage": 23.5, "resets_at": 1738425600 },
  "seven_day": { "used_percentage": 41.2, "resets_at": 1738857600 }
}
```

- `context_window.context_window_size` is the window of the current model (for example 200000, or 1000000 on a `[1m]` model).
- `current_usage` is an **object**, not a number. Tokens occupying the window are `input_tokens + cache_creation_input_tokens + cache_read_input_tokens`; `output_tokens` is the last reply, which only lands in the window on the next turn.
- `used_percentage` / `remaining_percentage` are 0 to 100 but arrive already rounded to whole numbers, so they are fine for a bar and useless for a token count.
- `total_input_tokens` matched the `current_usage` input sum exactly in a long multi-turn session, so it looks like the same current-context figure rather than a session total. The script does not rely on it.
- `used_percentage` on a rate-limit window is 0 to 100. `resets_at` is Unix epoch seconds.
- This is the only source of the limit data. There is no CLI command or API the script can call to fetch it early.

Official reference: https://code.claude.com/docs/en/statusline.md (see the "Available data" and "Rate limit usage" sections).

## Setup

1. Save the script below to `~/.claude/statusline-command.sh` and make it executable:

   ```bash
   chmod +x ~/.claude/statusline-command.sh
   ```

2. Point `~/.claude/settings.json` at it:

   ```json
   {
     "statusLine": {
       "type": "command",
       "command": "bash \"/Users/<you>/.claude/statusline-command.sh\""
     }
   }
   ```

3. Requires `jq` on PATH (`brew install jq`).

## The script

```bash
#!/bin/bash
# Claude Code statusline: model + remaining context + 5h/7d subscription usage limits.

input=$(cat)
model=$(printf '%s' "$input" | jq -r '.model.display_name // empty')

[ -n "$model" ] && printf '\033[2m%s\033[0m' "$model"

# Usage limits (Pro/Max only; absent until first API response of the session)
now=$(date +%s)

# countdown: seconds -> "3d4h" / "2h13m" / "5m" / "now"
countdown() {
  local s=$(( $1 - now ))
  [ "$s" -le 0 ] && { printf 'now'; return; }
  local d=$((s/86400)) h=$(((s%86400)/3600)) m=$(((s%3600)/60))
  if [ "$d" -gt 0 ]; then printf '%dd%dh' "$d" "$h"
  elif [ "$h" -gt 0 ]; then printf '%dh%dm' "$h" "$m"
  else printf '%dm' "$m"; fi
}

# render "label [bar] NN% reset" for one window; color bar by usage
limit_seg() {
  local label=$1 pct=$2 reset=$3
  [ -z "$pct" ] && return
  local p; p=$(printf '%.0f' "$pct")
  local fill=$(( (p*5 + 50) / 100 )) i bar=""
  for ((i=0;i<5;i++)); do [ "$i" -lt "$fill" ] && bar+="━" || bar+="─"; done
  local col=32; [ "$p" -ge 70 ] && col=33; [ "$p" -ge 90 ] && col=31
  local cd=""; [ -n "$reset" ] && cd=" $(countdown "$reset")"
  printf ' \033[2m%s\033[0m \033[%sm%s\033[0m \033[2m%d%%%s\033[0m' "$label" "$col" "$bar" "$p" "$cd"
}

ctx=$(printf '%s' "$input" | jq -r '.context_window.used_percentage // empty')
if [ -n "$ctx" ]; then
  # current_usage is an object; context = everything that is fed back in as input
  free=$(printf '%s' "$input" | jq -r '.context_window | (.context_window_size - (.current_usage | .input_tokens + .cache_creation_input_tokens + .cache_read_input_tokens)) / 1000 | floor')
  printf ' \033[2m|\033[0m'
  limit_seg ctx "$ctx" ""
  printf ' \033[2m(%dk left)\033[0m' "$free"
fi

five=$(printf '%s' "$input" | jq -r '.rate_limits.five_hour.used_percentage // empty')
five_r=$(printf '%s' "$input" | jq -r '.rate_limits.five_hour.resets_at // empty')
week=$(printf '%s' "$input" | jq -r '.rate_limits.seven_day.used_percentage // empty')
week_r=$(printf '%s' "$input" | jq -r '.rate_limits.seven_day.resets_at // empty')
if [ -n "$five" ] || [ -n "$week" ]; then
  printf ' \033[2m|\033[0m'
  limit_seg 5h "$five" "$five_r"
  limit_seg 7d "$week" "$week_r"
fi
```

## How to verify without waiting for real data

Feed the script fake JSON on stdin:

```bash
now=$(date +%s); f=$((now+11520)); w=$((now+360000))
echo "{\"model\":{\"display_name\":\"Opus 5\"},\"context_window\":{\"context_window_size\":1000000,\"current_usage\":{\"input_tokens\":2,\"output_tokens\":139,\"cache_creation_input_tokens\":487,\"cache_read_input_tokens\":236511},\"used_percentage\":23.7},\"rate_limits\":{\"five_hour\":{\"used_percentage\":19,\"resets_at\":$f},\"seven_day\":{\"used_percentage\":20,\"resets_at\":$w}}}" \
  | bash ~/.claude/statusline-command.sh
```

Test the no-data (fresh start) case by dropping `rate_limits` and `context_window`; only the model should print. Drop just one of them to confirm the other segment still renders on its own.

To see the **real** payload instead of a hand-written one, dump stdin from inside the script for one render:

```bash
# add as the line right after `input=$(cat)`, run any command, then remove it
printf '%s' "$input" > /tmp/statusline-input-debug.json
```

Then `jq . /tmp/statusline-input-debug.json`. This is the only reliable way to check field names and shapes; the schema is not published anywhere else in full.

## Gotchas

- **Empty on a fresh session is expected, not a bug.** `rate_limits` is absent until the first API response of the session arrives, so the limits segment stays hidden at startup and appears after the first turn. There is no way to populate it earlier because the script has no independent source for the numbers.
- **Pro/Max only.** The `rate_limits` field is sent only for Claude.ai Pro/Max subscribers. On API/console billing it never appears, so the segment is always hidden. If you never see numbers even mid-session, that is why.
- **Caching last-seen values does not help enough.** Writing the numbers to a cache file to show "real but stale" figures on the next fresh start works mechanically, but the percentages are stale until the first response repopulates them, and it still shows nothing on the very first ever use. We tried it and reverted it; keep it hidden-until-live.
- **Context is available immediately, limits are not.** `context_window` is computed locally from the session transcript, so it renders from the first turn and keeps updating between API calls. That is why the context segment gets its own `|` separator instead of sharing the limits one, which can be absent.
- **The context percentage counts what is used, not what is left.** The number next to the `ctx` bar rises toward 100 percent, so the yellow/red thresholds fire when the window is nearly full. Swap to `.context_window.remaining_percentage` in the `ctx=` line if you prefer a bar that drains, but then the color thresholds need inverting too.
- **`(NNNk left)` is floored thousands, not exact tokens.** The jq expression divides by 1000 and floors, so it undercounts by up to 999 tokens. Fine as a glance number, useless for precise budgeting.
- **A constant `(0k left)` means the jq expression returned null.** `current_usage` is an object, so treating it as a number (`context_window_size - current_usage`) makes jq emit nothing, and `printf '%d'` on an empty string prints `0`. Any jq typo fails the same silent way. If the number looks stuck, run the jq expression by hand against a dumped payload before touching anything else.
- **Window size follows the model.** A `[1m]` model reports `context_window_size: 1000000`, a standard one 200000. The script never hardcodes the size, so switching models mid-session recomputes both the bar and the "left" figure correctly.
- **Auto-compact fires before 100 percent.** The bar reaching red does not mean the session dies; Claude Code compacts earlier. Treat red as "a compaction is coming", not "out of room".
- **`jq` is required.** No `jq` on PATH means the field extraction silently yields empty and the segment never shows.
- **Bar resolution is coarse.** Width is 5 cells, so each cell is 20 percent; the rounding (`(p*5 + 50)/100`) means anything 90 percent or over fills all 5. Widen by changing the `5` in both `fill` and the loop bound if you want finer steps.
- **Reset uses absolute time.** The countdown is recomputed from `resets_at` (absolute epoch) against `now` on every render, so it stays correct regardless of when the data was fetched.
- **Colors are raw ANSI.** `\033[2m` = dim, `32/33/31` = green/yellow/red. Terminals that do not support these will show the escape codes literally.
- **Plugin badges.** This script deliberately does not append ponytail/caveman statusline badges. If you want them, re-add the `bash .../ponytail-statusline.sh` and `.../caveman-statusline.sh` calls at the end.
