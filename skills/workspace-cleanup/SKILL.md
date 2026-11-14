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

Run from the workspace root. The run is a `chore` item on the board (the `board` skill), and every count and size below goes in its `evidence/`.

## 1. Measure before

Save `board.py check`, `du -sh .workspace/board/artifacts` and `df -h .` as `evidence/before.txt`. A `check` that fails before the run is fixed first, so a failure after it is the run's own.

## 2. Prune the board

`board.py prune` lists, changing nothing, each file it would take from work done 7 days ago or more, with the totals, then each idle one-off topic. The `board` skill's command table says what it takes and what it keeps.

- **Ask once before `--yes`**, naming the totals, unless the user's ask named this pass. `--yes` moves each entry into a new `~/.Trash/board-prune-<time>-<suffix>/` folder, so the user can put one back until they empty the Trash.
- **Save the listing** as `evidence/prune.txt` before `--yes`.
- **An idle topic** goes only on the user's word per topic: copy `board.db` into the item folder, `board.py rm <topic>`, then move its folder to the same Trash folder.

## 3. Compress what stays

`board.py compact` compresses the large files of work done 60 days ago or more.

## 4. Hand the rest to its owner

| What | Owner |
| --- | --- |
| Worktrees and branches whose pull request merged | `repos-sync`, phase 3: `bash ../agents/scripts/repos-sync/prune.sh` reports, `--yes` removes; `sh` fails on its bash syntax |
| Rust and Tauri build trees | `tauri-builds`, its "Cleanup" section |
| Docker images, volumes and build cache | the workspace's own Docker skill, when it has one |
| uv's cache, `~/.cache/uv`, shared by every workspace | this run: `uv cache prune` drops the cached environments and unused packages, and the next `uv run` rebuilds what it needs from what stays; no ask. Save its output in `evidence/` |

## 5. Measure after

Save the same measures as `evidence/after.txt`. `check` exits 0, or the run is not done: a done item that lost its only proof gets the file back from the Trash folder. Report the space freed and what was kept, then `mv <id> done`.
