---
type: Finding
---
# Opus 5.5 effort: `medium` against `high` on desktop app defect fixes — 2026-10-24

On real defect fixes in one of the user's desktop apps, Opus 5.5 at `high` made better fixes than at `medium` and cost 26% more. The hidden tests passed at both levels; a blind review of the diffs ranked the `high` run better in 14 of 16 pairs. The run record is pruned; this page holds its figures. Opus 5.6 has its own page, [opus-5-6-effort-medium-vs-high-2026-12-22.md](opus-5-6-effort-medium-vs-high-2026-12-22.md).

## What was measured

- **Tasks**: the app's defect fixes replayed from the parent of each real fix commit: D-171, D-193 to D-202, D-203, D-204 to D-210.
- **Runs**: 2 per task per level, each a headless `claude -p --effort <level>` session alone in its own worktree, with the same prompt and no subagents.
- **Checks**:
  - The real fix's tests, kept only where a correct fix of the defect titles must pass them.
  - A blind review of the shuffled diffs, one fresh reviewer per task.
  - Cost from each run's result, tokens and time from its transcript.

## Result

| Level | Total cost | Output tokens | Mean blind rank (1 best of 4) | Mean correctness (1–5) | Mean test quality (1–5) | Tests broken |
| --- | --- | --- | --- | --- | --- | --- |
| `medium` | $10.78 | 133,151 | 3.25 | 4.13 | 3.50 | 1 |
| `high` | $13.57 | 173,031 | 1.75 | 4.88 | 4.50 | 0 |

- **The tests do not show the gap.** Every run passed every in-scope test.
- **`medium` misses the edges.**
  - The same bug in a second caller: the window's environment read in D-171.
  - A lone `\r` in D-203.
  - A rule the fix had to keep: the cause's own `caused by:` line in D-200.
  - A stale-state race fixed only half: D-207.
- **The cost gap per task** ran from +15% to +38%.
- **Anthropic's guidance** compares Opus 5.5 at `medium` with Opus 5 at `high` ([calibrate effort](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-5#calibrate-effort)). This sweep compares the two levels of Opus 5.5 on our work. For that question, our measurement says `high` gives better fixes.

## Limits

- 2 runs per level and one reviewer per task. The reviewers read the diffs and ran nothing; a hidden-test run confirms only the T2 regression.
- Solo defect fixes in that app, of 6 to 22 minutes. Not tested: Alteos services work, long sessions, subagents, `xhigh`, `max`.
