---
type: Development Plan
---
# SQLite board work blocks

This page is the split of the SQLite board build into work blocks: what makes a block independent, each block, the coverage of the acceptance checklist, the seams between blocks, and what is not a block.

The lines each block builds are the ids in [1-acceptance-checklist.md](1-acceptance-checklist.md). The design is in [sqlite-board.md](../technical-specs/sqlite-board.md).

## 1. What makes a block independent here

A block is independent when everything it consumes is the schema, the status table and the query module of the design, or a board as it is on disk today.

- **The schema and the status table in the design** are the contract. The page block builds against a database made by the DDL; the migration block writes rows by the schema; the consumers block queries by it.
- **`scripts/boardq.py`** is the one module every block imports or inlines. The store block creates it, and every other block starts once it exists.
- **The markdown boards as they are on 2026-11-04** are the input of the migration block, and the old `board.py` at git commit `ca4ac9c` of `alteos` is its oracle.
- **Each block edits its own files.** Store edits `board.py`, `boardq.py` and `test_board.sh`. Page edits `assets/board.html`, `assets/page.py` and the `view` and `url` functions of `board.py`. Migration edits the `migrate` function of `board.py`, the boards, `.gitignore` and `.gitattributes`. Consumers edits the hooks, the hook tests, `stale-targets.sh` and every rule, skill and doc file.

## Block 1: Store

The database, the query module, every command on it, and the status model.

- **What it builds.** S1, S2, S3, S4, S5, S6, S7, T1, T2, T3.
- **What it assumes.** CPython 3.14 through uv with its stdlib `sqlite3` (SQLite 3.53.1 on 2026-11-04). The id forms, the reserved folder names, the `artifacts/evidence/` rule and the `gh pr view` call of today's script. Nothing from another block.
- **How it is proved on its own.** `sh scripts/test_board.sh` on a temp database prints only `ok` lines, with the parallel `mv` run among its checks.
- **Risk.** Every agent session runs this script on every piece of work; a refusal that misreads an id form stops work across the workspaces. The driver is the check.

## Block 2: Page

`board.html` rendered by its own script from the embedded rows.

- **What it builds.** P1, P2, P3, P4, P5.
- **What it assumes.** Block 1: `boardq.py` and a database its DDL made. agent-browser's Chrome on the machine for the proof.
- **How it is proved on its own.** `board.py view` on a temp database, then headless Chrome over `file://` dumps the DOM with a column per status and the cards; the `ui-check` pass on the rendered page.
- **Risk.** The page is a snapshot taken at the last board write; a board written by another session shows after the next `view`.

## Block 3: Migration

The `migrate` command, and the move of each board from markdown to the database.

- **What it builds.** M1, M2, M3.
- **What it assumes.** Block 1: the schema and the write path. The markdown boards and the old script at `ca4ac9c` as the oracle. In `alteos`, the git repo and the `sqlite3` binary on `PATH` for the textconv.
- **How it is proved on its own.** The mapped old `json` equals the new `json` on each board, `check` exits 0, and `git ls-files .workspace/board` lists `board.db` and `.jira-site` only.
- **Risk.** The removal of the `.md` files is the one step that loses data when the diff was wrong. The diff runs before the removal, and git holds the files before the commit.

## Block 4: Consumers

Every hook, script, rule, skill and doc that reads the board or names a status.

- **What it builds.** C1, C2, C3.
- **What it assumes.** Block 1: the schema the hook queries and the status names the text uses. A migrated board for the live proof of the hook.
- **How it is proved on its own.** The hook test drivers pass; the status grep over the three trees hits only the mapping table and the records of past runs.
- **Risk.** A rule file naming a retired status sends an agent to a `mv` the script refuses. The grep is the check.

## Coverage

Every line of [1-acceptance-checklist.md](1-acceptance-checklist.md) lands in a block. The checklist has 21 lines; all 21 are claimed, and none is shared.

| Source line | Claimed by | Shared? | Where each half lives |
| --- | --- | --- | --- |
| S1 | Block 1 | no | |
| S2 | Block 1 | no | |
| S3 | Block 1 | no | |
| S4 | Block 1 | no | |
| S5 | Block 1 | no | |
| S6 | Block 1 | no | |
| S7 | Block 1 | no | |
| T1 | Block 1 | no | |
| T2 | Block 1 | no | |
| T3 | Block 1 | no | |
| P1 | Block 2 | no | |
| P2 | Block 2 | no | |
| P3 | Block 2 | no | |
| P4 | Block 2 | no | |
| P5 | Block 2 | no | |
| M1 | Block 3 | no | |
| M2 | Block 3 | no | |
| M3 | Block 3 | no | |
| C1 | Block 4 | no | |
| C2 | Block 4 | no | |
| C3 | Block 4 | no | |

## Seams

| Seam | Blocks | What crosses it | How each side works without the other |
| --- | --- | --- | --- |
| `boardq.py` and the DDL | 1 and 2 | `dump`, the status table, a database file | Block 2 builds against a database made by the DDL and the JSON `view` writes from it |
| the schema | 1 and 3 | the tables `migrate` inserts into | Block 3 inserts by the schema in the design; block 1 needs no migrated board |
| the schema and the status names | 1 and 4 | the query of `board-gate.py`, the names in the text | Block 4 writes the query and the names from the design; block 1 needs no consumer |
| a migrated board | 3 and 4 | the live hook proof | Block 4's driver proves the hook on a temp database; the live proof waits for block 3 |

## What is not a block

- **The page's data** is a line in block 1's `view`, not a block: the rows dumped to JSON into the template.
- **The `.jira-site` file** is unchanged and belongs to no block.
- **The `board-reference.md` record** keeps the names of the runs it recorded and belongs to no block.
