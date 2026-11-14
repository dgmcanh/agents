---
type: Technical Spec
---
# The work board on SQLite

This page is the design of the work board rebuilt on SQLite: the scope, the layout on disk, the schema, the statuses and their reasons, the commands, the board page, git, the migration, and every file that reads or writes the board.

## Scope

The `board` skill at `~/workspace/agents/skills/board/`, the boards it serves, and every file that calls its script, reads a board file or names a board status.

- **The boards**: `alteos/.workspace/board/`, tracked by the `alteos` git repo, and `self/.workspace/board/`, in a folder with no git repo.
- **The script**: `scripts/board.py`, every command an agent or a skill runs on a board.
- **The page**: `board.html` at the workspace root, the read-only kanban a person opens over `file://`.
- **Out of scope**: the plan docs under `docs/<topic>/`, which stay the source of what an item is, and the run files under `artifacts/`, which stay files.

## Layout on disk

One database holds every topic, block, item and log line. The folders hold only run files.

```
.workspace/board/
  board.db                                    topics, blocks, items, log
  .jira-site                                  one line, the Jira URL prefix (unchanged)
  artifacts/<topic>/                          run files the topic's items share; evidence/ inside it
  artifacts/<topic>/<KEY>/                    a ticket's run files; evidence/ inside it
  artifacts/<topic>/<block folder>/           run files a block's items share; evidence/ inside it
  artifacts/<topic>/<block folder>/<id>/      an item's run files; evidence/ inside it
```

- **No `item.md`, `block.md`, `topic.md`, `_status/`, `.lock` or `Links:` line.** `show` prints an item from the database. SQLite's own lock serialises writers.
- **A folder exists only once a run file lands in it.** An item with no artifacts has no folder.
- **The block folder name** is the block id, plus a slug when the id is a number (`13-business-events`), and is stored on the block row. The item folder name is the item id. `artifacts`, `runs`, `evidence`, `work` and `_status` stay reserved names.
- **The page** is still written to `<workspace>/board.html`, for a board under `.workspace/` only.

## Schema

| Table | Columns | Key |
| --- | --- | --- |
| `topic` | `id`, `title`, `docs`, `jira` | `id` |
| `block` | `topic`, `id`, `title`, `docs`, `jira`, `folder` | `topic, id` |
| `item` | `topic`, `block`, `id`, `kind`, `title`, `status`, `reason`, `owner`, `since`, `size`, `rows`, `fixes`, `landed`, `evidence`, `jira`, `pr` | `topic, block, id`; `id` unique across the table |
| `log` | `topic`, `block`, `item`, `at`, `status`, `reason`, `owner`, `note` | rowid, in write order |

- **An item id is unique across the board.** `add` refuses an id another topic or block holds. A plan row is added as `<topic>.<row>` (`board.1.1`), a ticket as its key, a defect as the next free `D-<n>`.
- **Every column is text.** A ticket on its topic has `block` `''`. `pr` holds the urls space-separated, as today. `since` and `at` are `YYYY-MM-DD HH:MM`.
- **`kind` is `item` or `defect`**, checked by the table. `status` and `reason` are checked by the script against the table below, and `check` reads them back.
- **The journal is the default rollback journal, not WAL**, so the committed `board.db` is one file with no `-wal` or `-shm` beside it. The connection sets `busy_timeout` to 5000 ms.
- **The DDL, the status table and every query live in `scripts/boardq.py`**, imported by `board.py`; `view` embeds its `dump` into the page. `board.py` creates the database on the first write when none exists.

## Statuses and reasons

A status has an optional reason from a fixed list. `mv` refuses a status outside the table and a reason outside its status's list.

| Status | Reasons | Means | Counts as open for `--stale` |
| --- | --- | --- | --- |
| `todo` | none, `specified` | not started; `specified` once the brief and design are ready | no |
| `on hold` | `blocked`, `parked`, `waiting` | needs a ruling, a permission or a person; parked by the `park` skill; waiting on an outside event | yes |
| `in progress` | none | being built | yes |
| `in review` | none, `testing` | the gate is green and a review or test pass is pending; `testing` once it landed on the served tree | yes |
| `done` | none, `wont do`, `duplicate`, `spec`, `known` | verified with proof; or closed by a ruling, the reason naming it | no |

- **A status is typed with a space or a hyphen** (`in progress`, `in-progress`); the database stores the form with the space.
- **`done` with no reason needs evidence**: files under the item's `evidence/`, or an `evidence:` path to proof outside the item's folder that is not a park card. `done` with a reason needs none.
- **`ls` hides `done`** unless `--all` or `--status done`; the log note of a reasoned `done` carries the ruling's text.
- **`land` sets `in review` with reason `testing`** unless the item is `done`. `prs` lands each `in review` item with no reason whose pull requests all merged.
- **Mapping from the retired statuses**, applied once by `migrate`:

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

## Commands

`board.py` finds the board by walking up from the cwd to `.workspace/board`; `--root <dir>` or `BOARD=<dir>` overrides. An item is named by its id; the forms `<block>/<id>`, `<topic>/<id>` and `<topic>/<block>/<id>` still resolve.

| Command | Does |
| --- | --- |
| `ls [topic] [--status s] [--kind k] [--all] [--stale DAYS]` | one line per open item: `status/reason` as one word (`in-review/testing`), days in status, topic, id, kind, title, owner; ends with the `check` fault count while `check` fails |
| `find <word>...` | the items whose fields or log hold every word |
| `show <id>` | prints the item as a `key: value` block and its log lines |
| `topic <topic>` | prints the topic's fields and its blocks |
| `add <topic> [<block>] <id> --title T [--kind defect --fixes <id>] [--rows p] [--size S] [--jira KEY] [--pr URL] [--status s --reason r --owner x --note t] [--evidence p]` | inserts the item at `todo`, or at `--status` with its owner; a missing topic or block row is inserted with the id as its title |
| `mv <id> <status> [--reason r] [--owner x] [--note t] [--pr URL] [--evidence p]` | sets status, reason, `since`, owner; appends a log row; rewrites the page |
| `log <id> "<note>" [--owner x]` | appends a log row with the current status and reason |
| `land <sha> <id>...` | records the commit; sets `in review` with reason `testing` unless `done` |
| `prs` | lands each `in review` item with no reason whose pull requests all merged; the closed-unmerged and `warn` lines stay |
| `view` | rewrites `board.html` |
| `url [topic] [--q words] [--defects] [--closed]` | rewrites `board.html` and prints its `file://` url with the filters in its query |
| `json` | every item with its log, as a JSON list |
| `check` | exit 1 on a status or reason outside the table, a `done` with no reason and no evidence, an `evidence:` path at a park card, a folder at the board root other than `artifacts/`, a topic folder with no topic row, or an `artifacts/` folder under `artifacts/`; `warn` on a `fixes` target not on the board, and on a folder under a topic or block with no row |
| `rm <topic>` | deletes the topic's rows and prints the folder left for the person to remove |
| `migrate` | reads an `item.md`, `block.md` and `topic.md` board under the root into `board.db`, with the mapping above; an id held by more than one item becomes `<topic>.<id>` on each of them, their folders are renamed to match, and an `evidence:` path through a renamed folder, relative or absolute, follows it; a `- ` log line with a date but no time maps its status word like any other; one with no date, or whose word is no status, is kept whole in its note; refuses to run on a root that already holds `board.db` |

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

`migrate` runs once per board, then the markdown board is removed.

1. `board.py migrate` reads every `topic.md`, `block.md` and `item.md`, renames each id held by more than one item to `<topic>.<id>` with its folder, inserts the rows, parses each log line `- <date time> <status> (<owner>): <note>` into a log row with the mapped status and reason, and prints the counts of topics, blocks, items and log rows.
2. The old script's `json` output, mapped by the table above and by the renamed ids, is diffed against the new `json` output: every item, every field, every log line.
3. `migrate` builds the database in a temp file beside `board.db` and renames the folders only after the database is in place, so a failed run leaves no `board.db` and moves nothing.
4. `check` exits 0.
5. The `.md` files and `_status/` are removed: `git rm` in `alteos`, `rm` in `self`.

## Files that read or write the board

| File | Today | After |
| --- | --- | --- |
| `~/workspace/agents/hooks/board-gate.py` | globs `item.md` and reads the frontmatter | queries `board.db` read-only with `sqlite3`; open means `in progress` or `in review`; a board folder with no `board.db` gates nothing |
| `~/workspace/agents/hooks/tests/test_board_gate.sh` | names an `item.md` path as the board file never gated | names an `artifacts/` path |
| `~/workspace/agents/hooks/dod-gate.py` | `.workspace/board/` paths count as scratch | unchanged |
| `~/workspace/agents/skills/tauri-builds/scripts/stale-targets.sh` | reads `status:` from the `item.md` above a target | reads it through `board.py show` |
| `~/workspace/agents/scripts/repos-sync/run.sh` | runs `board.py prs` | unchanged |
| `~/workspace/agents/skills/board/SKILL.md` | the layout, statuses and commands of the markdown board | the layout, statuses and commands of this page |
| `~/workspace/agents/skills/board/scripts/test_board.sh` | drives every command on a temp markdown board | drives every command on a temp database |
| `~/workspace/agents/rules.md`, `docs/definition-of-done.md`, `docs/doc-rules.md`, `agents/tester.md`, `skills/park/SKILL.md`, `skills/intake/SKILL.md`, `skills/repos-sync/SKILL.md`, `skills/manual-test/references/workflow.md`, `skills/writing/references/checklist.md`, `README.md` | name a retired status, `item.md` or `_status/` | name the new status and layout |
| `alteos/.claude/skills/jira-pick/SKILL.md`, `firefighting/SKILL.md`, `pr-land/SKILL.md`, `pr-create/SKILL.md`, `sbox-digest/SKILL.md`, `alteos/.claude/docs/README.md`, `self/CLAUDE.md` | name a retired status | name the new status |
| `~/workspace/agents/docs/board-reference.md` | records runs on the markdown board | unchanged, a record |
