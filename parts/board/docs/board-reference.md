---
type: Reference
---
# The work board

This page is a reference on how other tools and vendor guidance keep an agent's work state, and what our own runs of the `board` skill measured. Every source was read on 2026-10-25.

## What the sources say

| Source | Date | What it says |
| --- | --- | --- |
| [Anthropic: Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) | 2025-11-26 | State lives in files: a progress file, a JSON feature list and git. "We prompt coding agents to edit this file only by changing the status of a passes field." "It is unacceptable to remove or edit tests." A new session first reads "the git logs and progress files", then the feature list. |
| [The Kanban Guide](https://kanbanguides.org/english/), v2025.5 | 2025-05-01 | Work Item Age is a required measure: "The elapsed time between when a work item started and the current date". Managing the flow includes "Ensuring work items do not age unnecessarily". |
| [Backlog.md issue #843](https://github.com/MrLesk/Backlog.md/issues/843) | closed 2026-08-07 | "`task edit` loses concurrent writes silently": the lock that guarded task creation never covered the edit path. |
| [Task Master issue #1567](https://github.com/eyaltoledano/claude-task-master/issues/1567) | closed | "Race condition when multiple Claude Code windows write to tasks.json". |
| [Beads: gates](https://github.com/gastownhall/beads/blob/main/docs/workflows/gates.md) | read 2026-10-25 | A `gh:pr` gate waits for "a pull request to merge" and a `gh:run` gate for "a GitHub Actions workflow to complete successfully"; `bd gate check` polls `gh` for both. |
| [Claude Code changelog](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md), 2.1.233 | 2026-08-14 | The task tools "are no longer available on Opus 4.8, Sonnet 5, Fable 5, Mythos 5, and newer models; set `CLAUDE_CODE_ENABLE_TODO_TOOLS=1` to bring them back". |

## Our runs

All on 2026-10-25, on the `alteos` board of 355 items.

- **Parallel writes.** 3 loops of 100 `board.py mv` each, on a copy of the board, before the lock: 100 and then 117 of 300 runs exited with a traceback from the `_status/` rebuild, and 1 move was refused as `not on the board` after it read an item file another run was rewriting. With the lock and the atomic write: no traceback, every log line kept.
- **A move took 0.24 s**, because every `mv` rewrote every topic, block and item file.
- **`check` failed on 28 faults** before the cleanup. 8 `done` items had no evidence, and each was moved to `done` between 2026-10-22 and 2026-10-24, after the evidence rule existed.
- **5 of 10 `built` items with a pull request** had every pull request merged or closed, one of them merged 12 days earlier.
- **210 of 355 items had the owner `main` or none**, out of 48 distinct owner values.
- **A plan doc's delivery count had drifted**: a build order last edited on 2026-09-08 said 45 items were left, while Jira showed 6 of the matching tickets open. A register of 36 open search tickets had 27 of them done.

## Our runs on the SQLite board

On 2026-11-04, on the `alteos` board of 700 items, right after its migration from the markdown board.

- **A `log` write took 0.05 s** and `ls` 0.22 s, each as a `uv run` of the script; the markdown board's move was 0.24 s.
- **`board.db` was 1.0 MB and `board.html` 1.4 MB** with the database embedded as base64.
- **The migration renamed 90 of 700 items** whose id another item held, 14 of them open; on the `self` board 37 of 558. Every topic's plan rows were `1.1`, `2.1`, so a clash was the norm.
- **A `file://` page cannot fetch a sibling file and cannot load an ES module from `file://`** in Chrome, so the page carries its data inline. A PyScript page on Pyodide with `sqlite3` over the embedded database showed its columns in 1.0 s warm and 3.3 s cold, 0.85 s of it the interpreter's boot, about 6 MB on the wire cold; the same DOM on MicroPython in 0.05 s warm, with no `sqlite3`; the JavaScript page with the rows as JSON is the one kept.
