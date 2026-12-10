---
type: Development Plan
---
# SQLite board acceptance checklist

This page is the build checklist for the work board on SQLite: each line is a behaviour the full build makes demonstrable, followed by what gets built to demonstrate it.

The design each line builds against is in [sqlite-board.md](../technical-specs/sqlite-board.md).

## Store

Every board write lands in `board.db` and nothing else.

- **S1** On a temp board, `board.py add`, `mv`, `log`, `land` and `prs` write rows to `board.db`, and no `item.md`, `block.md`, `topic.md`, `_status/` or `.lock` appears under the root. Built: `scripts/boardq.py` with the DDL and the queries, and the write commands of `scripts/board.py` on `sqlite3`.
- **S2** Three shells each running 100 `board.py mv` on one item at the same time end with 300 log rows and no traceback. Built: the rollback journal and `busy_timeout` of the connection.
- **S3** `show <id>` prints the item's fields as `key: value` lines and its log lines; `ls`, `find` and `json` read the same rows. Built: the read commands on `boardq.py`.
- **S4** `check` exits 1 on a status or reason outside the table, a `done` with no reason and no evidence, an `evidence:` path at a park card, a folder under the root with no row, and an `evidence` or `work` folder outside `artifacts/`; it prints `warn` on a `fixes` target not on the board and exits 0 on a clean board. Built: `faults` over the rows and the folders.
- **S5** `rm <topic>` deletes the topic's rows and prints the folder left on disk. Built: the `rm` command.
- **S7** `add t other 1.1` on a board holding `1.1` in block `b` of topic `t` exits 1 naming `t/b`, and `add t2 b 1.1` exits 1 the same way; the id `board.1.1` is accepted. Built: the unique index on `item.id` and the check in `add`.
- **S6** `sh scripts/test_board.sh` drives every command on a temp database and prints only `ok` lines. Built: the rewritten driver.

## Statuses

The statuses are `todo`, `on hold`, `in progress`, `in review` and `done`, each with its reasons.

- **T1** `mv <id> dropped` and `mv <id> done --reason nonsense` exit 1 naming the allowed values, and the item is unchanged; `mv <id> in-progress` and `mv <id> "in progress"` both store `in progress`. Built: the status table in `boardq.py` and the check in `set_status`.
- **T2** `mv <id> done` with no evidence exits 1; `mv <id> done --reason "wont do"` succeeds with none; `ls` hides `done` and `--all` shows it; `ls --stale 7` lists only `on hold`, `in progress` and `in review` items at 7 days or more. Built: the evidence rule and the open set in `boardq.py`.
- **T3** `land <sha> <id>` sets `in review` with reason `testing` and keeps `done` as it is; `prs` lands an `in review` item with no reason whose pull requests all merged. Built: `land` and `prs` on the new statuses.

## Page

A person opens `board.html` over `file://` with no server and its script renders the board from the embedded rows.

- **P1** After `board.py view`, Chrome opening `file:///<workspace>/board.html` shows one column per status with the items of the database, loads nothing from the network, and `board.html` holds the rows and the statuses as JSON. Built: `assets/board.html` with its `__BOARD_DATA__` marker and `view` filling it from `boardq.dump`.
- **P2** The topic picker, the word search, the defects switch and the closed switch filter the cards; a url query sets them, and `localStorage` keeps the last state between opens; a card shows its reason as a tag and its stale mark at 7 days; a click opens the detail with the log; the copy button puts the work prompt on the clipboard. Built: the filter, card, detail and prompt code of the template's script.
- **P3** The rows the page renders come from the same query `board.py ls --all` runs. Built: `boardq.dump` in `view`.
- **P4** The page keeps the house style tokens and the light, dark and system themes of today's template, and the `ui-check` pass finds no geometry or transition fault. Built: the stylesheet of `assets/board.html`, kept.

- **P5** The columns of the live `alteos` board, 700 items, are visible within 0.3 s of the page load on a warm cache, read as `performance.now()` at the first `section.column`. Built: the JavaScript page with no runtime to boot.

## Migration

Each markdown board becomes a database with nothing lost.

- **M1** On a copy of the `alteos` board, `board.py migrate` prints the counts of topics, blocks, items and log rows, every id held by more than one item is `<topic>.<id>` with its folder renamed, and the old script's `json` mapped by the status table and the renamed ids equals the new `json`: every item, every field, every log line. Built: the `migrate` command and its log-line parser.
- **M2** The `alteos` board at `.workspace/board/` holds `board.db` and no `.md` file or `_status/`; `git ls-files .workspace/board` lists `board.db` and `.jira-site` only; `git diff HEAD~1 -- .workspace/board/board.db` prints SQL; `board.py check` exits 0; `board.py ls` lists the items that were open before. Built: the migration run, the `.gitignore` and `.gitattributes` lines, the textconv config and the commit.
- **M3** The `self` board holds `board.db` and no `.md` file or `_status/`; `board.py check` exits 0; `board.py ls` lists the items that were open before. Built: the migration run.

## Consumers

Every file that reads the board or names a status reads the database and the new names.

- **C1** `board-gate.py` refuses an edit in a tree whose branch carries a ticket id with no item at `in progress` or `in review` holding that id, and allows one with such an item; `sh hooks/tests/test_board_gate.sh` and `sh hooks/tests/dod-gate/run.sh` print only `ok` lines. Built: the `sqlite3` query in `board-gate.py` and the gate test's paths.
- **C2** `stale-targets.sh` prints the status of the item above each cargo target. Built: `board.py show` in the script.
- **C3** Across `~/workspace/agents`, `alteos/.claude`, `alteos/CLAUDE.md`, `alteos/.claude/docs`, `self/.claude`, `self/CLAUDE.md` and `self/.claude/docs`, a grep for `` `backlog` ``, `` `specified` ``, `` `building` ``, `` `built` ``, `` `testing` ``, `` `blocked` `` and `` `dropped` `` as a board status, and for `item.md` or `_status/` as a board path, hits only the mapping table of the design and the records of past runs. The `board` skill's `SKILL.md` describes the layout, statuses and commands of the design. Built: the edits to the files in the design's table of files.
