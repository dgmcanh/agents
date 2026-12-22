---
name: board-cleanup
description: >-
  Prune and compress the work board's artifacts and put items left in the wrong status where they stand. Load it on
  "clean up the board", "prune the board", "board artifacts are too big", "close the obsolete items", and as the
  board pass of a workspace cleanup. Not for one item's status (the `qboard` skill).
---

# Clean up the board

Run from the workspace root, on the run's `chore` item, after `add` and `mv` to in progress:

```bash
bash ~/.handbook/parts/board/skills/board-cleanup/scripts/board-cleanup.sh <item-id>
```

It saves every measure and output in the item's `evidence/` and prints one summary line per pass; the item stays where it is, for its caller to close. `sh ~/.handbook/parts/board/skills/board-cleanup/scripts/test_board_cleanup.sh` is its self-check.

| Pass | What the script does |
| --- | --- |
| Measure before | `qboard check` and the board's `artifacts/` size, as `board-before.txt`; a `check` that fails stops the run with exit 1, so a failure after it is the run's own |
| Board statuses | `qboard prs` lands each `in review` item whose pull requests all merged, and closes it on its proof; `qboard ls --stale 7` lists, as `stale.txt`, each item on hold, in progress or in review for 7 days or more. It moves no stale item itself |
| Board prune | `qboard prune` lists, as `prune.txt`, what work done 7 days ago or more would lose, then deletes each entry for good, with no ask and no copy in the Trash; the `qboard` skill's command table says what it takes and keeps |
| Board compact | `qboard compact` links big files to `blobs/` and compresses the large files of work done 60 days ago or more |
| Measure after | the same measures as `board-after.txt`, and the board's whole item list as `items.json` for later passes; a `check` that fails exits 1 |

## What stays yours

- **Run alone**, on "clean up the board", close the item at `done` with `board-summary.txt` as its note once the stale list below is worked; an exit 1 leaves it in progress.
- **Exit 1 after the run**: a done item lost its only proof, and the prune deleted it for good. File a defect against `qboard prune`, which should have kept that file, and `log` the loss on the item.
- **The stale list**: work every item of `stale.txt` with no ask; the user's ask to clean up is the yes. `show` it, then read what decides where it stands: each PR's state (`gh pr view <url> --json state,mergedAt,mergeCommit`), its ticket's status in the ticket tracker, the item its hold names, and whether its owner session still runs. Take the first row that fits:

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
- **An idle topic** on the summary goes only on the user's word per topic: copy the topic's `items/<topic>/` folder into the item folder, `qboard rm <topic>`, then delete its folder, and `log` it on the item.
