---
name: workspace-cleanup
description: >-
  Free disk in a workspace without losing what someone still reads: prune the work board's
  artifacts (screenshots, large binaries and scratch folders under done work, idle one-off
  topics), compress what stays, prune uv's cache, then hand the merged worktrees, the build trees
  and Docker to the skills that own them. Load it when the user says "cleanup the workspace", "clean up the
  board", "board artifacts are too big", "free disk in the workspace", "prune the board", or
  "do the same cleanup as in the other workspace". Not for one named project (`remove-project`),
  a Mac app (`mac-uninstall`), or a branch or worktree you made in this session (the shared rules).
---

# Clean up a workspace

Run from the workspace root. The run is a `chore` item on the board (the `board` skill): `add` it, `mv` it to in progress, then run the pass as code, never step by step:

```bash
bash "$HOME"/workspace/agents/skills/workspace-cleanup/scripts/cleanup.sh <item-id> [--yes]
```

It saves every measure and output in the item's `evidence/`, prints one summary line per pass, and moves the item to `done` with that summary as the log note. `sh scripts/test_cleanup.sh` is its self-check.

| Pass | What the script does |
| --- | --- |
| Measure before | `board.py check`, the board's `artifacts/` size and the free disk, as `before.txt`; a `check` that fails stops the run with exit 1, so a failure after it is the run's own |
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
- **An idle topic** on the summary goes only on the user's word per topic: copy `board.db` into the item folder, `board.py rm <topic>`, then move its folder to the same Trash folder, and `log` it on the item.
- **Docker** that is running, or not running with a large `Docker.raw`: offer the Docker skill's pass.
- **Report** the summary lines: the space freed, and what was kept.
