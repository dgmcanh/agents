---
name: board
description: 'The work board of a workspace — `.workspace/board/board.db`, one row per topic, work block and work item with its status and reason, moved only with `scripts/board.py`, and the `artifacts/` folder beside it holding only run files. Load it before starting any piece of work — a ticket, a review, a repro, a plan item — since each one is an item first, before adding an item or a defect to the board, before changing any item''s status, before reading what is in flight, and when the user says "add to the board", "put it on the board", "move 13.1 to in review", "mark D-3 done", "what is on the board", "what is in flight", "board check", "show me the board", or "show me the board of the TOPIC topic". Not for the local-stack service claims — that board is `.workspace/local-stack-board.md` — not for planning the items themselves, which the `planning-work` skill owns, and not for whether an item''s work is really done, which `claim-verify` answers.'
---
# The work board

One board per workspace, at `.workspace/board/`. It mirrors how work is planned: a topic (`docs/<topic>/`, an epic) holds work blocks which hold work items, and a ticket is an item that sits on its topic with no block. A defect is an item too. The board says where each item stands; the plan docs say what it is.

## Layout

```
.workspace/board/
  board.db                                   every topic, block, item and log line
  .jira-site                                 one line, the Jira URL prefix (https://<site>.atlassian.net/browse/)
  artifacts/<topic>/                         artifacts the topic's items share, outside any block; evidence/ inside it
  artifacts/<topic>/<KEY>/                   a ticket's artifacts; evidence/ inside it
  artifacts/<topic>/<block folder>/          artifacts a block's items share (an area's case runs); evidence/ inside it
  artifacts/<topic>/<block folder>/<id>/     an item's artifacts: notes, scripts, patches, builds, scratch
  artifacts/<topic>/<block folder>/<id>/evidence/   the item's proof: what a run showed, saved when it showed it
```

- **The database holds what an item is on the board**; the folders hold only what the work leaves. A folder exists once a run file lands in it, and an item with no artifacts has no folder. `show` names the folder and what it holds, so never `ls` it: `mkdir -p` it when the first file lands. Every folder sits under `artifacts/`, so the board root holds only `board.db`, `.jira-site` and `artifacts/`. A topic or block folder holds its item folders beside the artifacts its items share. No `item.md`, `block.md`, `topic.md` or `_status/`: `show` prints an item, `topic` prints a topic, and SQLite's own lock serialises writers.
- **An item id is unique across the board.** `add` refuses an id another topic or block holds. A plan row is added as `<topic>.<row>` (`board.1.1`), a ticket as its key, a defect as the next free `D-<n>` of the whole board. The forms `<block>/<id>`, `<topic>/<id>` and `<topic>/<block>/<id>` still resolve.
- **The item folder is named by the item id**, the block folder by the block id plus a slug when the id is a number (`13-business-events`), stored on the block row; `artifacts`, `runs`, `evidence`, `work` and `_status` are reserved names at every level.
- **The tables**: `topic` (`id`, `title`, `docs`, `jira`), `block` (`topic`, `id`, `title`, `docs`, `jira`, `folder`), `item` (`topic`, `block`, `id`, `kind`, `title`, `status`, `reason`, `owner`, `since`, `size`, `rows`, `fixes`, `landed`, `evidence`, `jira`, `pr`) and `log` (`topic`, `block`, `item`, `at`, `status`, `reason`, `owner`, `note`). Every column is text; a ticket on its topic has `block` `''`; `owner` is who moved the item last, the Claude Code session id unless `--owner` named another, so `claude --resume <owner>` reopens that session; `evidence` is a path, relative to the item folder, only when the proof lives outside the item's `evidence/`; `pr` holds the urls space-separated. `scripts/boardq.py` owns the schema, the status table and the queries; `view` embeds its `dump` into the page.
- **The log is the item's history**: one row per change, printed by `show` as `- <date time> <status>[/<reason>] (<owner>): <note>`. `mv` and `land` write one, and `log` adds one for a ruling or a reason.- **An item's files go where their kind goes.** Ask of each file: does it say what the item is, does it show what happened, or does it help the work along?
  - **Details** — what the item is, why, the plan line, where it stands: the item row and the topic's `docs/`. Never a file under the item folder.
  - **Evidence** — `evidence/`: a file that shows what happened, saved right after it happened and never overwritten by a re-run. The test record (`test-run.md`, the case table with its results), `logs-<run>/`, `shots-<run>/`, captured payloads, saved inputs and outputs, a PR review doc with its verified findings, the evidence page.
  - **Other artifacts** — the item folder, beside `evidence/`: everything else the work leaves. Build and fix notes, a design note, runner scripts, a patch, binaries (`bin/`), scratch exports, half-done drafts. An artifact can explain or reproduce the evidence, but it proves nothing by itself.

  A file that fits no kind is not kept. Nor is a file something else rebuilds or already holds: a cache folder (`.terraform/`, a browser profile's caches, which `check` fails), or a copy of an input with its own home, such as a product configuration, which the item names by its version and source path instead. A re-run writes new evidence beside the old (`logs-<run>-2/`), never over it. A `git worktree` is the one run file that stays outside the board, in `.workspace/.wt/<name>`.
- **A done item needs evidence, not other artifacts.** It has files under its `evidence/`, or an `evidence:` path to where they are (a block's shared `../evidence/<area>`, say): a file, or a folder with a file in it, never the item's own folder. `check` fails a done item with neither, and fails a folder at the board root other than `artifacts/`, and an `artifacts/` folder anywhere under it. It trusts that `evidence/` holds only evidence, so a note or a script put there makes `check` pass on nothing.
- **The move that leaves a topic with no open item deletes its park card and handover**: once `board.py ls <topic>` lists no item, only its hidden count, delete `<workspace root>/<topic>.prompt.md` and `.workspace/board/artifacts/<topic>/handover.md`.
- **A park card or handover is never evidence.** `<topic>.prompt.md` and `artifacts/<topic>/handover.md` are rewritten at every park, so they prove nothing: an `evidence:` path never points at one, and `check` fails an item whose path names a card. The proof a handover cites lives in the item's `evidence/`, and the handover links there.
- **Older item folders may mix evidence and other artifacts under `evidence/`.** Leave them, and file new ones by kind.
- **The topic's `docs/` folder stays the source of what an item is**; the board holds only where it stands. The `rows` field points from the item to its plan heading.

## Statuses and reasons

A board may drop statuses: `<board root>/dropped-statuses` lists one per line (`in review`), and every command then treats them as not existing; `land` only records the commit.

A status has an optional reason from a fixed list; `mv` refuses any other status or reason. A status is typed with a space or a hyphen (`in progress`, `in-progress`).

| Status | Reasons | Means | Open for `--stale` |
| --- | --- | --- | --- |
| `todo` | none, `specified` | not started; `specified` once the brief and design are ready | no |
| `on hold` | `blocked`, `parked`, `waiting` | needs a ruling, a permission or a person; parked by the `park` skill; waiting on an outside event. The log line names which | yes |
| `in progress` | none | being built | yes |
| `in review` | none, `testing` | the gate is green and a review or test pass is pending; `testing` once it landed on the served tree, cases running | yes |
| `done` | none, `wont do`, `duplicate`, `spec`, `known` | verified with proof; or closed by a ruling, the reason naming it and the log line saying why | no |

A defect skips `specified` as a rule. In review is not tested and tested is not done: `.claude/docs/definition-of-done.md` owns what each step needs. `done` with no reason needs evidence; `done` with a reason needs none.

## Commands

`scripts/board.py` finds the board by walking up from the cwd to `.workspace/board`; `--root <dir>` or `BOARD=<dir>` overrides.

| Command | Does |
| --- | --- |
| `ls [topic] [--status s] [--kind k] [--all] [--stale DAYS]` | one line per open item: `status/reason`, days in that status, topic, id, kind, title, owner; `done` stays hidden unless `--all` or `--status done`; `--stale DAYS` keeps the `on hold`, `in progress` and `in review` items at least that many days in their status; ends with `(check fails: <n>; …)` while `check` fails |
| `find <word>...` | the items whose id, title, fields or log hold every word, same one-line form |
| `show <id>` | prints the item's fields as `key: value` lines, its `folder:` relative to the cwd, its `files:` one level deep with `evidence/`'s, or `none` when no file has landed yet, and its log |
| `topic <topic>` | prints the topic's fields and its blocks |
| `add <topic> [<block>] <id> --title T [--kind defect --fixes <id>] [--rows <path>] [--size S] [--jira KEY] [--pr URL] [--status s --reason r --owner x --note t] [--evidence <path>]` | creates the item at `todo`, or straight at `--status` with its owner, this session's id unless `--owner` names another; `--status done` needs `--evidence` or `--reason`; with no block it puts a ticket on its topic; a missing topic or block row is inserted with the id as its title |
| `mv <id> <status> [--reason r] [--owner x] [--note t] [--pr URL] [--drop-pr URL ...] [--evidence <path>]` | sets the status, the reason, `since` and the owner (this session's id unless `--owner` names another), adds the PR url and the `evidence:` path when given, removes each `--drop-pr` url and refuses one the item lacks, appends the log row, rewrites the page; refuses `done` with no reason while the item has no evidence, where a dot file such as `.DS_Store` is not evidence; on `done`, prints an `unblocked:` line for each item on hold whose current hold names this id, which you move on or log why it still waits |
| `log <id> "<note>" [--owner x]` | appends a log row with the current status and reason and the note; the status, `since` and the owner stay |
| `rename <id> <new-id> [--jira KEY] [--owner x]` | changes the id; the log, every `fixes` that points at it and the item folder follow, a log line names the old id; `--jira` sets the key; refuses a taken or reserved id |
| `land <sha> <id>...` | records the commit, sets `in review` with reason `testing` unless the item is `done`; keeps the owner |
| `prs` | lands each `in review` item with no reason whose pull requests have all merged, on the merge commit of the one merged last, and moves it on to `done` when it has proof, a file under `evidence/` or an `evidence:` path that exists; prints `<item>: closed unmerged, needs a ruling: <url>` for a PR closed unmerged, and a `warn` line for a PR `gh` cannot read. `/repos-sync` runs it after its cleanup |
| `view` | rebuilds `board.html` |
| `url [topic] [--q words] [--defects] [--closed]` | refreshes `board.html` and prints its `file://` url, the filters in its query; refuses a topic with no item |
| `json` | every item with its log, as a JSON list, for a tool or a UI |
| `check` | exit 1 on a status or reason outside the table, a done item with no reason and no evidence, an `evidence:` path at a park card, a folder at the board root other than `artifacts/`, a topic folder with no topic row, an `artifacts/` folder under `artifacts/`, or a cache folder (`.terraform`, `Code Cache`, `Cache_Data`, `GPUCache`) anywhere under it; `warn` on a `fixes` target not on the board, on a folder under a topic or block with no row, which is fine for the artifacts its items share, on a file over 20 MB, and on an item, block or topic folder holding over 200 MB of its own files |
| `compact [--days 60] [--dry-run]` | compresses with zstd, in place as `<name>.zst` with its modified time kept, each file over 1 MB whose item, or every item of its block or topic for a shared folder, has been `done` for `--days` or more; skips images, PDFs and archives, a file a `docs/` page or an `evidence:` path names, and a file that shrinks by less than 10%; `--dry-run` lists the files it would try. Read one back with `zstd -dc <name>.zst`. `/repos-sync` runs it after `prs` |
| `prune [--days 7] [--yes]` | lists, under each item, block or topic whose items are all `done` for `--days` or more, the screenshots (`.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`), the Mach-O and ELF binaries over 20 MB and the `scratch-*` folders that are not an item or block folder, then each `idle topic <topic>` whose items are all done that long, with no `docs/<topic>` folder and nothing linking its folder; keeps a file an `evidence:` path names or sits under, a file or folder a `.md` under `docs/`, `.claude/` or the workspace root links, an image a doc names, and the files a done item would lose when nothing else proves it; `--yes` moves each entry under its board path into a new `board-prune-<time>-<suffix>/` folder in `~/.Trash`, or in `$BOARD_TRASH`, and removes no topic. The `workspace-cleanup` skill runs it |
| `rm <topic>` | deletes the topic's rows and names the folder left for you to remove |
| `migrate` | reads an `item.md`, `block.md` and `topic.md` board under the root into a new `board.db`, mapping the retired statuses and prefixing each id held by more than one item with its topic; ran once per board on 2026-11-04 |

## Rules

- **A status changes only through `mv` or `land`**, never by a direct write to the database. The log row it writes is the history; put the reason's text in `--note`.
- **Work that changes something is an item before it starts**; which work that is, and the read-only work that takes no item, is the register rule in `../agents/rules.md`. `add` it where the plan has no item yet, then `mv <id> in-progress` before the first edit. The topic is the last segment of its `docs/` path; the block follows the next rule. Each defect is added as it is found (`add --kind defect --fixes <id>`), with the next free `D-<n>` of the whole board. A change with no item has no owner and is not started.
- **The block is what the work belongs to, never whether an agent planned it.** Take the first that fits:
  1. **A plan block** — the item is a row in the topic's `development/` plan. The block is that plan block, the id is `<topic>.<row>`, and `rows` points at the row.
  2. **A ticket** — the work has its own tracker ticket (a story, a task, a bug, a sub-task). The ticket is an item on its topic, with no block, and its id is the key: `add <topic> <KEY> --title "<ticket summary>" --jira <KEY>`. A ticket split into pieces splits in the tracker, so each sub-task is its own item by its own key; a row of the ticket's own plan goes in that plan's block. An item that gets its own ticket after it was added, a plan row included, takes the key as its id: `rename <id> <KEY> --jira <KEY>`; `rows` keeps the plan link. A `jira` that names an epic, or the ticket of a PR under review, is a link and leaves the id alone.
  3. **`plan`** — the work writes or extends the topic's plan: its specs, blocks, items and build order (the `planning-work` skill).
  4. **`investigation`** — the outcome is a finding, from a job whose skill puts its run on the board (a bug hunt, a firefighting repro), or a defect found while reading. Other read-only work takes no item.
  5. **`chore`** — the outcome is a change to the workspace itself: a skill, a hook, a rule, the board, the tooling.
  6. **`epic`** — any other work on the topic that no plan row or ticket carries: a change to the product, a doc about it. The topic is the epic, so where the topic row has a `jira`, the item's `jira` is that key.

  A PR review is the exception: its topic keeps one block per repository, one item per PR number. Unplanned or urgent is a fact about the item, not a place: say it in the log line, never in a block name. Never make a catch-all block (`adhoc`, `misc`, `other`); a piece of work that fits none of the blocks above needs a new kind of block, which is a ruling for the user.
- **Move it as the work moves, and it is part of done**: `in review` at the gate, `in review --reason testing` on a land, `on hold --reason blocked` with the reason in the note, `done --reason <ruling>` when it will not be done, `done` only with the evidence in the item's `evidence/`. `.claude/docs/definition-of-done.md` names the board state each section needs; a hand-over with an item left at `in progress` or `in review` and no owner is not done.
- **A `done` needs its evidence in place first**: the files under the item's `evidence/`, or the `evidence:` path. `mv` refuses `done` without it, and `check` catches a direct write; run `check` before a park or a report.
- **An item left in one status shows its age**: `ls --stale <days>` lists what has sat. Move each to where it truly stands, or name in its log line what it waits for.
- **Read the board through the script only**: `ls` for what is open, `find <words>` to look something up, `show <id>` for one item, `topic <topic>` for a topic's docs line. Never query `board.db` by hand into your context; one `ls` is a screen. `git diff` on `board.db` prints SQL through the `sqlite3` textconv the `alteos` clone configures.
- **`board.html` at the workspace root is the board for a person**: a read-only kanban, one column per status, a card per item with its reason as a tag, rendered offline from the rows `view` embeds in the page as JSON. A click opens the item's detail: its fields and log, then its evidence, its other artifacts and its docs (the plan row's section, the block's and the topic's doc), each file shown inline by kind. The detail reads `.workspace/board-detail/`, one script per item and per doc, which `scripts/boarddetail.py` rewrites on each write for the items whose files changed. `view` writes both from `assets/board.html` on every board write, for a board under `.workspace/`; never edit either, and keep them out of git. When the user asks to see the board, or the board of a topic, run `url` with that topic and give them the link it prints; never open a browser for them.

## Self-check

`sh scripts/test_board.sh` drives every command on a temp database, `sh scripts/test_page.sh` renders the page in agent-browser's Chrome, and `sh scripts/test_migrate.sh` migrates a markdown board; each prints `ok` or `FAIL` per check.
