---
type: Reference
---
# Status line: context, limits and the weekly forecast

The status line shows the model, the context left, the 5-hour and weekly use of the signed-in account, and whether that use lasts until the weekly reset. The script is `scripts/statusline/statusline.py`. The `claude-code` part sets it as `statusLine` in `~/.claude/settings.json`, which every account shares.

## What it shows

```
Opus 5.6 | ctx ━━━━━━━ 30% (700k left) | 5h ━━━━━━━ 47% 3h22m 7d ━━━━━━━ 77% 1d6h | <email> (<organization>)
```

Each bar has 7 cells of one height, told apart by colour: bright for used, dark grey for the rest. The percentage is the share used, and the time after it is what is left until that window resets.

- **`ctx` and `5h`** are green under 70%, yellow from 70% and red from 90%.
- **`7d`** has faded cells for what the account will use by its reset at the current pace. Its colour is the forecast:

| Colour | Means |
| --- | --- |
| Green | This account lasts until its reset |
| Yellow | This account runs out before its reset, and another account carries the work |
| Red | Every account is empty at the same time; `out Sat 03:00` after the bar says when |

A full `7d` bar means that this week runs out: a pace that lasts keeps the last cell grey until the used cells reach it.

## Where the figures come from

Claude Code pipes a JSON object to the script. The [status line page](https://code.claude.com/docs/en/statusline) lists every field; the limits are these:

```json
"rate_limits": {
  "five_hour": { "used_percentage": 23.5, "resets_at": 1738425600 },
  "seven_day": { "used_percentage": 41.2, "resets_at": 1738857600 }
}
```

- **The limits are absent until the first answer of a session**, and a window is dropped once its reset passes. The segment then stays hidden.
- **No field tells of a 2x offer or of a model's own weekly limit**, such as Fable's.
- **`context_window.used_percentage` counts against the auto-compact window**, so the script works out both context figures from `total_input_tokens` and the full window.

## The saved limits

Each render with a 5-hour figure saves the account's limits to `<config dir>/state/rate-limits.json`. The account launcher and the usage alert read that file, and the forecast reads the other accounts' files.

| Field | Holds |
| --- | --- |
| `five_hour`, `five_resets_at` | The 5-hour use and its reset |
| `seven_day`, `seven_resets_at` | The weekly use and its reset |
| `seven_day_before` | All the use of the week before, `null` when it was never seen |
| `seven_day_cleared` | Use of this week that a limit reset took off the meter |
| `cleared_at` | When the last limit reset was seen, kept across weeks |
| `at` | When the file was written |
| `account` | The id of the signed-in account; the record starts afresh when another one signs in |

A session that sat idle still holds the limits of its last answer. A reading is taken as older, and not saved, in these cases:

- Its week has ended, or its 5-hour window ends before the saved one.
- Its weekly use is lower and it has no 5-hour window left.
- It is in the same 5-hour window with a weekly use up to 10 points lower, or with the same weekly use and a lower 5-hour use.
- The limits were reset this week, and its weekly use is 10 points or more higher in the same 5-hour window or with none left.

Such a session shows the saved weekly use instead of its own.

## How the forecast works

- **Pace:** the use of this week so far, with the week before filling in for the days still to come: on day 2, 2/7 of the pace is this week's and 5/7 is last week's. With no week before on file, it is this week's use over the days since the week began, counted as at least 1 day.
- **All accounts together:** the paces add up. The use comes off the account that resets first, and each account is full again at its reset, up to the latest reset. This holds while every account is on the same plan tier. An account disabled with `claude-account disable` is left out.
- **An offer that counts use at half rate** is a start and end time in `HALF_RATE`. Add the dates of each new offer there by hand. Days inside one count half, in the pace and in the time still to come.
- **A limit reset in the middle of a week** clears the use and keeps the reset time. A drop of 10 points or more is read as one, and the cleared use still counts in the pace.

The pace was chosen by a backtest on 2026-12-22, over a month of use on one machine. It missed the use left by 3 to 6 points in the last 2 days of a week, by 10 to 16 on days 3 to 5, and by 11 to 30 on the first 2 days. The use so far alone, the last 24 hours, the last 3 days and a repeat of last week were each worse in at least one of those spans.

## Offers

Tags after the `7d` bar tell of the offers announced to the account:

| Tag | Means |
| --- | --- |
| `2x` | The known offer is running, and the account has its notice |
| `free reset` | The offer's one-time limit reset is not used yet, and its deadline has not passed |
| `new offer` | The account has a notice or a limit reset that the script does not know |

- **The source is undocumented.** Claude Code caches the notices in `cachedFeatureFlags` of the account's `.claude.json`: `tengu_rate_limit_promo_notices` holds the text and `tengu_goofy_hippo.grantId` names the limit reset. No documented field, event or feed carries them. An update that renames a flag makes the tags disappear; the forecast never reads them.
- **A used limit reset is worked out**, as nothing on the machine says so: the weekly use dropped by 10 points or more since the offer began (`cleared_at` in the saved limits). One used below 10% is missed, and the tag then stays until the deadline.
- **On `new offer`**, read its terms, then set `HALF_RATE`, `OFFER_NOTICE`, `RESET_GRANT` and `RESET_LAPSES` in the script.

## Limits of the forecast

- Another account's figure is as old as its last session on this machine.
- Use that stops at a full 5-hour window is not modelled.

## Check it

`uv run scripts/statusline/test_statusline.py` runs the tests. Pipe a JSON object with the fields above into the script to see one render, with `HOME` and `CLAUDE_CONFIG_DIR` set to scratch folders, since a render saves the limits it is given.
