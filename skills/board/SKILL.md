---
name: board
description: 'The work board of a workspace — `.workspace/board/`, one folder per topic, work block and work item, the status in each item''s frontmatter, moved only with `scripts/board.py`. Load it before starting any piece of work — a ticket, a review, a repro, a plan item — since each one is an item first, before adding an item or a defect to the board, before changing any item''s status, before reading what is in flight, and when the user says "add to the board", "put it on the board", "move 13.1 to testing", "mark D-3 done", "what is on the board", "what is in flight", "board check", "show me the board", or "show me the board of the <topic> topic". Not for the local-stack service claims — that board is `.workspace/local-stack-board.md` — and not for planning the items themselves, which the `planning-work` skill owns.'
---

# The work board

One board per workspace, at `.workspace/board/`. It mirrors how work is planned: a topic (`docs/<topic>/`, an epic) holds work blocks which hold work items, and a ticket is an item that sits on its topic with no block. A defect is an item too. The board says where each item stands; the plan docs say what it is.

## Layout

```
.workspace/board/
  _status/<status>/<topic>.<id>   generated links to the item files, for `ls`
  .lock                           held by board.py while a command writes, so writes from parallel sessions never mix
  <topic>/topic.md                            id, title, docs, jira
  <topic>/<KEY>/item.md                       a ticket: an item on its topic, named by its key
  <topic>/<block>/block.md                    id, title, docs, jira
  <topic>/<block>/<id>/item.md                the item: frontmatter plus a log of dated lines
  <topic>/<block>/<id>/artifacts/             what the work leaves: notes, scripts, patches, builds, scratch
  <topic>/<block>/<id>/artifacts/evidence/    the item's proof: what a run showed, saved when it showed it
  <topic>/<block>/artifacts/evidence/         proof a block's items share (an area's case runs)
  <topic>/artifacts/evidence/                 proof the topic's items share, outside any block
```

- **The item folder is named by the item id** (`13.1`, `infra.1`, `D-42`, `BU-U1`, a ticket key, a PR number under its repo block), so `ls <block>/` lists the ids. A folder under a topic is an item when it holds `item.md` and a block when it holds `block.md`; `artifacts`, `runs`, `evidence`, `work` and `_status` are reserved names, at every level. An id is unique within its block; `show`, `mv` and `land` take `<block>/<id>`, `<topic>/<id>` or `<topic>/<block>/<id>` when the bare id is in more than one block. The block folder is the block id plus a slug when the id is a number (`13-business-events`); the script reads ids from the files, never from folder names.
- **Frontmatter is plain `key: value` lines**, strings only. An item has `id`, `kind` (`item` or `defect`), `title`, `status`, `owner` (who moved it last: the Claude Code session id unless `--owner` named another, so `claude --resume <owner>` reopens that session), `since`, `size`, `rows` (the plan line), `fixes` (a defect: the item it broke), `landed` (the commit), `evidence` (a path, only when the proof lives outside `artifacts/evidence/`: a file, or a folder with a file in it, never the item's own folder and never a board file such as another item's `item.md`), `jira`, `pr` (the pull request urls, space separated).
- **The body opens with a generated `Links:` line**, then the log. The line turns `docs`, `rows`, `evidence`, the `artifacts/` folder, `jira` and `pr` into clickable relative links, since a frontmatter value never renders as one; the script rewrites it on every write and `view` refreshes it everywhere. The Jira URL prefix is read from the board root (`.workspace/board/.jira-site`, tracked), one line such as `https://<site>.atlassian.net/browse/`.
- **The log is the rest of the body**: `- <date time> <status> (<owner>): <note>`, one line per change. `mv` writes it, and `log` adds one for a ruling or a reason.

  An example `item.md`:

  ```
  ---
  id: 13.1
  kind: item
  title: Emit the business event on policy cancel
  status: testing
  owner: dev-1
  since: 2026-10-12 14:20
  size: M
  rows: docs/flow-engine/development/03-build-order.md#131
  fixes:
  landed: 3f2a9c1
  evidence:
  jira: ABC-123
  pr: https://github.com/org/repo/pull/42
  ---
  Links: [rows](../../../../../docs/flow-engine/development/03-build-order.md#131) · [evidence](artifacts/evidence/) · [artifacts](artifacts/) · [ABC-123](https://example.atlassian.net/browse/ABC-123) · [PR #42](https://github.com/org/repo/pull/42)

  - 2026-10-12 09:05 building (dev-1): started
  - 2026-10-12 14:20 testing (dev-1): landed 3f2a9c1
  ```
- **An item's files go where their kind goes.** Ask of each file: does it say what the item is, does it show what happened, or does it help the work along?
  - **Details** — what the item is, why, the plan line, where it stands: `item.md` and the topic's `docs/`. Never a file under the item folder.
  - **Evidence** — `artifacts/evidence/`: a file that shows what happened, saved right after it happened and never overwritten by a re-run. The test record (`test-run.md`, the case table with its results), `logs-<run>/`, `shots-<run>/`, captured payloads, saved inputs and outputs, a PR review doc with its verified findings, the evidence page.
  - **Other artifacts** — `artifacts/`, beside `evidence/`: everything else the work leaves. Build and fix notes, a design note, runner scripts, a patch, binaries (`artifacts/bin/`), scratch exports, half-done drafts. An artifact can explain or reproduce the evidence, but it proves nothing by itself.

  A file that fits no kind is not kept. A re-run writes new evidence beside the old (`logs-<run>-2/`), never over it. A `git worktree` is the one run file that stays outside the board, in `.workspace/.wt/<name>`.
- **A done item needs evidence, not other artifacts.** It has files under its `artifacts/evidence/`, or an `evidence:` path to where they are (a block's shared `../artifacts/evidence/<area>`, say). `check` fails a done item with neither, and fails a bare `evidence/` or `work/` folder anywhere outside `artifacts/`. It trusts that `artifacts/evidence/` holds only evidence, so a note or a script put there makes `check` pass on nothing.
- **The move that leaves a topic with no open item deletes its park card and handover**: once `board.py ls <topic>` lists no item, only its hidden count, delete `<workspace root>/<topic>.prompt.md` and `.workspace/board/<topic>/artifacts/handover.md`.
- **A park card or handover is never evidence.** `<topic>.prompt.md` and `artifacts/handover.md` are rewritten at every park, so they prove nothing: an `evidence:` path never points at one, and `check` fails an item whose path names a card. The proof a handover cites lives in the item's `artifacts/evidence/`, and the handover links there.
- **Older item folders may mix evidence and other artifacts under `artifacts/evidence/`.** Leave them, and file new ones by kind.
- **The topic's `docs/` folder stays the source of what an item is**; the board holds only where it stands. The `rows` line points from the item to its plan heading.

## Statuses

`backlog` (not specified), `specified` (brief and design ready, nobody building), `building`, `built` (the gate is green, waiting for review or test), `testing` (landed on the served tree, cases running), `blocked` (needs a ruling, a permission or a person; the log line names which), `done` (verified, proof in place), `dropped` (will not be done: ruled `spec`, `known`, `wontfix`, a duplicate; the log line says why).

A defect skips `specified` as a rule. Built is not tested and tested is not done: `docs/agents/definition-of-done.md` owns what each step needs.

## Commands

`scripts/board.py` finds the board by walking up from the cwd to `.workspace/board`; `--root <dir>` or `BOARD=<dir>` overrides.

| Command | Does |
| --- | --- |
| `ls [topic] [--status s] [--kind k] [--all] [--stale DAYS]` | one line per open item: status, days in that status, topic, id, kind, title, owner; `done` and `dropped` stay hidden unless `--all` or `--status` names them; `--stale DAYS` keeps the `building`, `built`, `testing` and `blocked` items at least that many days in their status; ends with `(check fails: <n>; …)` while `check` fails |
| `find <word>...` | the items whose id, title, fields or log hold every word, same one-line form |
| `show <id>` | prints the item file |
| `add <topic> [<block>] <id> --title T [--kind defect --fixes <id>] [--rows <path>] [--size S] [--jira KEY] [--pr URL] [--status s --owner x --note t] [--evidence <path>]` | creates the item at `backlog`, or straight at `--status` with its owner, this session's id unless `--owner` names another; `--status done` needs `--evidence`; with no block it puts a ticket on its topic; writes a stub `topic.md` or `block.md` when missing, for you to fill |
| `mv <id> <status> [--owner x] [--note t] [--pr URL] [--evidence <path>]` | sets the status, `since` and the owner (this session's id unless `--owner` names another), adds the PR url and the `evidence:` path when given, appends the log line, rebuilds the view; refuses `done` while the item has no evidence, where a dot file such as `.DS_Store` is not evidence |
| `log <id> "<note>" [--owner x]` | appends a log line with the current status and the note; the status, `since` and the owner stay |
| `land <sha> <id>...` | records the commit, sets `testing` unless the item is `done`; keeps the owner |
| `prs` | lands each `built` item whose pull requests have all merged, on the merge commit of the one merged last; prints `<item>: closed unmerged, needs a ruling: <url>` for a PR closed unmerged, and a `warn` line for a PR `gh` cannot read. `/repos-sync` runs it after its cleanup |
| `view` | rebuilds the `_status/` links and `board.html` |
| `url [topic] [--q words] [--defects] [--closed]` | refreshes `board.html` and prints its `file://` url, the filters in its query; refuses a topic with no item |
| `json` | every item as a JSON list, for a tool or a UI |
| `check` | exit 1 on a bad status or kind, a duplicate id, a done item with no evidence, or a folder with no `item.md` |

## Rules

- **A status changes only through `mv` or `land`**, never by editing the line. The log line it writes is the history; put the reason in `--note`.
- **Every piece of work is an item before it starts.** A ticket, a plan item, a defect, a PR review, a firefighting repro, a doc change, an investigation: `add` it where the plan has no item yet, then `mv <id> building` before the first edit. The topic is the last segment of its `docs/` path; the block follows the next rule. Each defect is added as it is found (`add --kind defect --fixes <id>`), with the next free `D-<n>` of the whole board, not of the topic: an id taken in another topic makes `show`, `mv` and `land` need the `<topic>/<id>` form from then on. Work with no item has no owner and is not started.
- **The block is what the work belongs to, never whether an agent planned it.** Take the first that fits:
  1. **A plan block** — the item is a row in the topic's `development/` plan. The block is that plan block, and `rows` points at the row.
  2. **A ticket** — the work has its own tracker ticket (a story, a task, a bug, a sub-task). The ticket is an item on its topic, with no block, and its id is the key: `add <topic> <KEY> --title "<ticket summary>" --jira <KEY>` writes `<topic>/<KEY>/item.md`. A ticket split into pieces splits in the tracker, so each sub-task is its own item by its own key; a row of the ticket's own plan goes in that plan's block.
  3. **`plan`** — the work writes or extends the topic's plan: its specs, blocks, items and build order (the `planning-work` skill).
  4. **`investigation`** — the outcome is a finding: a repro, a map of how something works, a question answered.
  5. **`chore`** — the outcome is a change to the workspace itself: a skill, a hook, a rule, the board, the tooling.
  6. **`epic`** — any other work on the topic that no plan row or ticket carries: a change to the product, a doc about it. The topic is the epic, so where `topic.md` has a `jira:` key, the item's `jira` is that key.

  A PR review is the exception: its topic keeps one block per repository, one item per PR number. Unplanned or urgent is a fact about the item, not a place: say it in the log line, never in a block name. Never make a catch-all block (`adhoc`, `misc`, `other`); a piece of work that fits none of the blocks above needs a new kind of block, which is a ruling for the user.
- **Move it as the work moves, and it is part of done**: `built` at the gate, `testing` on a land, `blocked` with the reason, `dropped` with the ruling, `done` only with the evidence in the item's `artifacts/evidence/`. `docs/agents/definition-of-done.md` names the board state each section needs; a hand-over with an item left at `building` or `built` and no owner is not done.
- **A `done` needs its evidence in place first**: the files under `artifacts/evidence/`, or the `evidence:` path. `mv` refuses `done` without it, and `check` catches a hand edit; run `check` before a park or a report.
- **An item left in one status shows its age**: `ls --stale <days>` lists what has sat. Move each to where it truly stands, or name in its log line what it waits for.
- **Read the board through the script only**: `ls` for what is open, `find <words>` to look something up, `show <id>` for one item. Never `cat` a whole topic folder or `_status/` into your context; one `ls` is a screen. A person uses `ls _status/<status>` in the folder.
- **`board.html` at the workspace root is the board for a person**: a read-only kanban, one column per status, a card per item, its log on click. `view` writes it from `assets/board.html` on every board write, for a board under `.workspace/`; never edit it, and keep it out of git. When the user asks to see the board, or the board of a topic, run `url` with that topic and give them the link it prints; never open a browser for them.
- **`_status/` is generated**, a link per item under its status folder; never edit it, never treat it as the truth: the truth is each `item.md`. It stays out of git with every `artifacts/` and `runs/` folder.

## Self-check

`sh scripts/test_board.sh` drives every command on a temp board and prints `ok` or `FAIL` per check.
