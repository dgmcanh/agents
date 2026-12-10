---
type: Technical Spec
---
# The work board on SQLite

This page is the design of the work board rebuilt on SQLite: the scope, the board page, git, the migration, and every file that reads or writes the board.

## Scope

The `board` skill at `~/workspace/agents/parts/board/skills/board/`, the boards it serves, and every file that calls its script, reads a board file or names a board status.

- **The boards**: `alteos/.workspace/board/`, tracked by the `alteos` git repo, and `self/.workspace/board/`, in a folder with no git repo.
- **The script**: `scripts/board.py`, every command an agent or a skill runs on a board.
- **The page**: `board.html` at the workspace root, the read-only kanban a person opens over `file://`.
- **Out of scope**: the plan docs under `docs/<topic>/`, which stay the source of what an item is, and the run files under `artifacts/`, which stay files.

## Layout, schema, statuses and commands

The `board` skill's `SKILL.md` owns the layout, the statuses and the commands, and `scripts/boardq.py` owns the schema and the status table. This page keeps only the design choices they do not state.

- **The journal is the default rollback journal, not WAL**, so the committed `board.db` is one file with no `-wal` or `-shm` beside it. The connection sets `busy_timeout` to 5000 ms.

## The board page

`view` writes one self-contained `board.html`; a person opens it over `file://` and its JavaScript renders the kanban from the rows embedded in the page.

- **A `file://` page cannot fetch a sibling file and cannot load an ES module from `file://`** (Chrome 2026-11-04, headless run), so the page carries its data inline and loads nothing from the network. The workspace's own `.py` scripts cannot run in it: a Python runtime in the page (PyScript on Pyodide, measured 1.0 s warm and 3.3 s cold to the first columns, 0.85 s of it the interpreter's boot) only runs a copy of their source pasted in by `view`, and MicroPython has no `sqlite3`.
- **The template** is `assets/board.html`; `view` replaces the `__BOARD_DATA__` marker in `<script id="board-data" type="application/json">` with one JSON object: `root`, `jira`, `statuses`, `open` and `items`, the last being `boardq.dump` of the database, every item with its log lines.
- **The page's script** builds a column per status, a card per item with its reason as a tag and the last log note on an `on hold` card, the detail with the log on click, the filters (topic, words, defects, closed), set by the url query `url` writes and kept in `localStorage` between opens, the stale mark at 7 days, the copy-a-prompt button, and the theme switch.
- **The house style stays**: the tokens and the layout of the markdown board's template, with one hue per status.
- **The database can be read in JavaScript only as bytes the page carries**, through SQLite compiled to WebAssembly (sql.js, 961 KB inlined); the file beside the page stays out of reach, so it would be the same snapshot as the rows, at the cost of the wasm start. The page embeds the rows.

## Git

- **`alteos`**: `board.db` and `.jira-site` are tracked; the `artifacts/` folder stays ignored; the `_status/`, `**/*.md`, `runs/`, `evidence/` and `work/` lines of the board's `.gitignore` block go. `.gitattributes` holds `.workspace/board/board.db diff=sqlite3`, and the clone's `.git/config` holds `diff.sqlite3.textconv` as `sh -c 'sqlite3 "$0" .dump'`, so `git diff` and `git show` print SQL for the database.
- **`self`**: no git repo, nothing to track.
- **A board commit** stays `chore(board): <what moved> [<ticket or DPT-0>]`.

## Migration

The `migrate` command ran once per board on 2026-11-04, and was then removed from `board.py` with the markdown board script; git history holds them. The run took these steps.

1. `board.py migrate` reads every `topic.md`, `block.md` and `item.md`, renames each id held by more than one item to `<topic>.<id>` with its folder, inserts the rows, parses each log line `- <date time> <status> (<owner>): <note>` into a log row with the mapped status and reason, and prints the counts of topics, blocks, items and log rows.
2. The old script's `json` output, mapped by the table above and by the renamed ids, is diffed against the new `json` output: every item, every field, every log line.
3. `migrate` builds the database in a temp file beside `board.db` and renames the folders only after the database is in place, so a failed run leaves no `board.db` and moves nothing.
4. `check` exits 0.
5. The `.md` files and `_status/` are removed: `git rm` in `alteos`, `rm` in `self`.

- **Mapping from the retired statuses**, applied once by the migration:

| Retired | New status | Reason |
| --- | --- | --- |
| `backlog` | `todo` | none |
| `specified` | `todo` | `specified` |
| `building` | `in progress` | none |
| `built` | `in review` | none |
| `testing` | `in review` | `testing` |
| `blocked` | `on hold` | `blocked` |
| `done` | `done` | none |
| `dropped` | `done` | the first of `wont do`, `duplicate`, `spec`, `known` whose word (`wontfix` or `wont do`, `duplicate`, `spec`, `known`) the item's last `dropped` log line holds; `wont do` when none |

## Files that read or write the board

| File | Today | After |
| --- | --- | --- |
| `~/workspace/agents/parts/board/hooks/board-gate.py` | globs `item.md` and reads the frontmatter | queries `board.db` read-only with `sqlite3`; open means `in progress` or `in review`; a board folder with no `board.db` gates nothing |
| `~/workspace/agents/parts/board/hooks/tests/test_board_gate.sh` | names an `item.md` path as the board file never gated | names an `artifacts/` path |
| `~/workspace/agents/parts/done-gate/hooks/dod-gate.py` | `.workspace/board/` paths count as scratch | unchanged |
| `~/workspace/agents/parts/rust-tauri/skills/tauri-builds/scripts/stale-targets.py` | reads `status:` from the `item.md` above a target | reads it through `board.py show` |
| `~/workspace/agents/parts/repos-sync/scripts/repos-sync/repos_sync.py` | its `run` command runs `board.py prs` | unchanged |
| `~/workspace/agents/parts/board/skills/board/SKILL.md` | the layout, statuses and commands of the markdown board | the layout, statuses and commands of this page |
| `~/workspace/agents/parts/board/skills/board/scripts/test_board.py` | its cases ran on a temp markdown board | its cases run on a temp database |
| `~/workspace/agents/parts/core/rules/core.md`, `docs/definition-of-done.md`, `docs/doc-rules.md`, `agents/tester.md`, `skills/park/SKILL.md`, `skills/intake/SKILL.md`, `skills/repos-sync/SKILL.md`, `skills/manual-test/references/workflow.md`, `skills/writing/references/checklist.md`, `README.md` | name a retired status, `item.md` or `_status/` | name the new status and layout |
| `alteos/.claude/skills/jira-pick/SKILL.md`, `firefighting/SKILL.md`, `pr-land/SKILL.md`, `pr-create/SKILL.md`, `sbox-digest/SKILL.md`, `alteos/.claude/docs/README.md`, `self/CLAUDE.md` | name a retired status | name the new status |
| `~/workspace/agents/parts/board/docs/board-reference.md` | records runs on the markdown board | unchanged, a record |
