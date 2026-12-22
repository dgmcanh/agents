---
type: Finding
---
# Opus 5.6 effort: `medium` against `high` on Rust defect fixes — 2026-12-22

On real defect fixes in the user's Rust tools, Opus 5.6 at `high` made better fixes than at `medium` and cost 17% more. A blind review of the diffs ranked the `high` run better in 36 of 48 pairs. The gap is smaller than on Opus 5.5 ([opus-5-5-effort-medium-vs-high-2026-10-24.md](opus-5-5-effort-medium-vs-high-2026-10-24.md)).

## What was measured

- **Tasks**: defect fixes of a backend call tool and a work board tool, replayed from the parent of each real fix commit. One task bundles many defects; each other task is a single defect.
- **Runs**: 2 per task per level, each a headless `claude -p --effort <level>` session alone in its own copy of the repository, with the same prompt.
- **Checks**:
  - A blind review of the shuffled diffs, 2 fresh Opus reviewers per task.
  - The crate's whole test suite on each diff, against the same suite on the untouched code.
  - Cost, tokens and time from each run's own result.

## Result

| Level | Runs | Cost | Output tokens | Minutes | Mean blind rank (1 best of 4) | Mean correctness (1–5) | Mean test quality (1–5) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `medium` | 12 | $16.58 | 186,774 | 131 | 3.00 | 4.25 | 4.04 |
| `high` | 12 | $19.46 | 229,122 | 146 | 2.00 | 4.38 | 4.62 |

| Task | Cost `medium` | Cost `high` | Pairs `high` won, per reviewer |
| --- | --- | --- | --- |
| The bundle of defects | $5.64 | $6.75 | 1 of 4, 1 of 4 |
| A secret of several lines is not masked | $2.24 | $3.05 | 4 of 4, 4 of 4 |
| A repeated response header loses values | $2.11 | $2.43 | 4 of 4, 4 of 4 |
| A copied `curl` command does not follow redirects | $3.02 | $3.21 | 3 of 4, 3 of 4 |
| A header value past ASCII is dropped | $2.28 | $2.54 | 2 of 4, 2 of 4 |
| An import with a too long id leaves files behind | $1.29 | $1.49 | 4 of 4, 4 of 4 |

- **The test suite does not show the gap.** No diff broke a test at either level. One timing test failed once on a `high` diff under load, then passed 5 of 5 runs alone.
- **Most of the gap is in the tests a session writes.** Correctness is close.
- **`medium` tests less of the defect.** In the secret task, its integration tests leave out the Redis path the defect names.
- **`medium` won on the bundle**, so the gain from `high` does not hold for every shape of work.

## Limits

- 2 runs per level. The reviewers read the diffs and ran nothing.
- The sessions had no test fixture folder beside their copy, at either level, so they could not run most of the backend call tool's own suite. The suite was run on each diff afterwards, with the fixture.
- Rust fixes only. Not tested: TypeScript services work, long sessions, subagents, `xhigh`, `max`.
