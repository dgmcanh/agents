---
name: workspace-cleanup
description: >-
  Free disk in a workspace without losing what someone reads: the work board's own cleanup first, then merged
  worktrees, Rust build trees, uv's cache and Docker, each handed to its owner. Load it on "cleanup the workspace",
  "free disk in the workspace". Not for
  one project (`remove-project`), a Mac app (`mac-uninstall`), or this session's own branches.
---

# Clean up a workspace

Run from the workspace root. The run is a `chore` item on the work board: add it and move it to in progress, then:

1. **The board's own cleanup**, when the workspace has a work board: run its cleanup pass on the item, which prunes and compresses the board's artifacts and lists the stale items; work its stale list as that pass says.
2. **This pass, as code, never step by step**, with the item's `evidence/` folder and the board's item list the board pass left there, so each build tree shows its item's status:

   ```bash
   bash ~/.handbook/parts/housekeeping/skills/workspace-cleanup/scripts/cleanup.sh <evidence-dir> <evidence-dir>/items.json
   ```

   It saves every output in that folder and prints one summary line per pass. `sh ~/.handbook/parts/housekeeping/skills/workspace-cleanup/scripts/test_cleanup.sh` is its self-check.
3. **Close the item** at `done`, with both summaries as its note. An exit 1 from either pass leaves it in progress, with the failure in a log line.

| Pass | What the script does |
| --- | --- |
| Merged worktrees | `repos-sync` phase 3, `repos_sync.py prune --yes`, which removes only what its own safety rules allow |
| Build trees | the `stale` script each part's `build.toml` in the parts store declares, report only; that part's build skill owns a delete |
| uv cache | `uv cache prune`, shared by every workspace; the next `uv run` rebuilds what it needs |
| Docker | names whether it runs and the size of `Docker.raw`; the workspace's own Docker skill owns the delete |
| Disk free | the free disk before and after |

## What stays yours

- **Docker** that is running, or not running with a large `Docker.raw`: offer the Docker skill's pass.
- **Report** the summary lines: the space freed, what was kept, and the items you closed or moved.
