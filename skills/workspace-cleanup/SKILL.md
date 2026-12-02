---
name: workspace-cleanup
description: >-
  Free disk in a workspace without losing what someone reads, and put board items left in the wrong status
  where they stand: prune and compress the board's artifacts, close or move stale items, prune uv's cache, and
  hand worktrees, build trees and Docker to their owners. Load it on "cleanup the workspace", "clean up the
  board", "prune the board", "board artifacts are too big", "free disk in the workspace", "close the obsolete
  items". Not for
  one project (`remove-project`), a Mac app (`mac-uninstall`), or this session's own branches.
---

# Clean up a workspace

Run from the workspace root. The run is a `chore` item on the board (the `board` skill): `add` it, `mv` it to in progress, then run the pass as code, never step by step:

```bash
bash "$HOME"/workspace/agents/skills/workspace-cleanup/scripts/cleanup.sh <item-id> [--yes]
```

It saves every measure and output in the item's `evidence/`, prints one summary line per pass, and moves the item to `done` with that summary as the log note. `sh "$HOME"/workspace/agents/skills/workspace-cleanup/scripts/test_cleanup.sh` is its self-check.

| Pass | What the script does |
| --- | --- |
| Measure before | `board.py check`, the board's `artifacts/` size and the free disk, as `before.txt`; a `check` that fails stops the run with exit 1, so a failure after it is the run's own |
| Board statuses | `board.py prs` lands each `in review` item whose pull requests all merged, and closes it on its proof; `board.py ls --stale 7` lists, as `stale.txt`, each item on hold, in progress or in review for 7 days or more. It moves no stale item itself |
| Board prune | `board.py prune` lists, as `prune.txt`, what work done 7 days ago or more would lose; the `board` skill's command table says what it takes and keeps. With entries and no `--yes` it stops with exit 3 and an `ASK:` line, changing nothing |
| Board compact | `board.py compact` compresses the large files of work done 60 days ago or more |
| Merged worktrees | `repos-sync` phase 3, `repos_sync.py prune --yes`, which removes only what its own safety rules allow |
| Rust build trees | `stale-targets.py`, report only; the `tauri-builds` "Cleanup" section owns a delete |
| uv cache | `uv cache prune`, shared by every workspace; the next `uv run` rebuilds what it needs |
| Docker | names whether it runs and the size of `Docker.raw`; the workspace's own Docker skill owns the delete |
| Measure after | the same measures as `after.txt`; a `check` that fails, or a failed worktree remove, exits 1 and leaves the item in progress |

## What stays yours

- **Exit 3**: ask once, naming the totals from the `ASK:` line, then re-run with `--yes`. Pass `--yes` on the first run when the user's ask named this pass. `--yes` moves each entry into a new `~/.Trash/board-prune-<time>-<suffix>/` folder, so the user can put one back until they empty the Trash.
- **Exit 1 after the run**: a done item lost its only proof; put the file back from that Trash folder, then re-run.
- **The stale list**: work every item of `stale.txt` with no ask; the user's ask to clean up is the yes. `show` it, then read what decides where it stands: each PR's state (`gh pr view <url> --json state,mergedAt,mergeCommit`), its tracker ticket's status, the item its hold names, and whether its owner still runs (`peerctl.py sessions` from the `peers` skill). Take the first row that fits:

  | What you find | Move |
  | --- | --- |
  | Every PR merged | `land <merge sha> <id>`, then `mv <id> done` when its `evidence/` holds proof; with none it stays `in review/testing`, and a `log` line names the missing proof |
  | Its ticket closed as not to be done, or a PR closed unmerged with that ticket closed | `mv <id> done --reason 'wont do' --note "<the ticket or PR that says so>"` |
  | Another item or ticket carries the same work | `mv <id> done --reason duplicate --note "<that id>"` |
  | A PR closed unmerged with its ticket still open | a ruling: list these in one ask, naming each item, its PR and its ticket |
  | Its hold names an item now done | `mv <id> todo`, or `in progress` when its owner still runs |
  | `in progress` or `in review` with no owner session running | `mv <id> on-hold --reason parked --note "<what is left>"` |
  | It still waits on a person, an event or a ruling | `log <id> "<what it waits for>"` |

  Never move an item whose owner session still runs; `log` what you found instead. Then `log` the moves on the cleanup item in one line.
- **An idle topic** on the summary goes only on the user's word per topic: copy `board.db` into the item folder, `board.py rm <topic>`, then move its folder to the same Trash folder, and `log` it on the item.
- **Docker** that is running, or not running with a large `Docker.raw`: offer the Docker skill's pass.
- **Report** the summary lines: the space freed, what was kept, and the items you closed or moved.
