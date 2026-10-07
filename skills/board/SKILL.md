---
name: board
description: 'The work board of a workspace — `.workspace/board/`, one folder per topic, work block and work item, the status in each item''s frontmatter, moved only with `scripts/board.py`. Load it before adding an item or a defect to the board, before changing any item''s status, before reading what is in flight, and when the user says "add to the board", "put it on the board", "move 13.1 to testing", "mark D-3 done", "what is on the board", "what is in flight", "board check", or "show me the board". Not for the local-stack service claims — that board is `.workspace/local-stack-board.md` — and not for planning the items themselves, which the `planning-work` skill owns.'
---

# The work board

One board per workspace, at `.workspace/board/`. It mirrors how work is planned: a topic (`docs/<topic>/`, an epic) holds work blocks (stories) which hold work items (sub-tasks). A defect is an item too. The board says where each item stands; the plan docs say what it is.

## Layout

```
.workspace/board/
  _status/<status>/<topic>.<id>   generated links to the item files, for `ls`
  <topic>/topic.md                id, title, docs, jira
  <topic>/<block>/block.md        id, title, docs, jira
  <topic>/<block>/<id>/item.md    the item: frontmatter plus a log of dated lines
  <topic>/<block>/<id>/evidence/  the item's proof: what a run showed, saved when it showed it
  <topic>/<block>/<id>/work/      the item's other run files: notes, scripts, builds, scratch
  <topic>/<block>/evidence/       proof a block's items share (an area's case runs)
  <topic>/evidence/<crew>/        a crew run's leftovers that belong to no block
  <topic>/runs/<crew>/            the crew's own files: README, log, briefs, catches; git-ignored
```

- **The item folder is named by the item id** (`13.1`, `infra.1`, `D-42`, `BU-U1`, a PR number under its repo block), so `ls <block>/` lists the ids. An id is unique within its block; `show`, `mv` and `land` take `<block>/<id>` or `<topic>/<block>/<id>` when the bare id is in more than one block. The block folder is the block id plus a slug when the id is a number (`13-business-events`); the script reads ids from the files, never from folder names.
- **Frontmatter is plain `key: value` lines**, strings only. An item has `id`, `kind` (`item` or `defect`), `title`, `status`, `owner`, `since`, `size`, `rows` (the plan line), `fixes` (a defect: the item it broke), `landed` (the commit), `evidence` (a path, only when the proof lives outside `evidence/`), `jira`, `pr` (the pull request urls, space separated).
- **The body opens with a generated `Links:` line**, then the log. The line turns `docs`, `rows`, `evidence`, the `work/` folder, `jira` and `pr` into clickable relative links, since a frontmatter value never renders as one; the script rewrites it on every write and `view` refreshes it everywhere. The Jira URL prefix is read from `<root>/.jira-site` (tracked), one line such as `https://<site>.atlassian.net/browse/`.
- **The log is the rest of the body**: `- <date time> <status> (<owner>): <note>`, one line per change. `mv` writes it; add a line by hand for a ruling or a reason.
- **An item's files go where their kind goes.** Ask of each file: does it say what the item is, does it show what happened, or does it help the work along?
  - **Details** — what the item is, why, the plan line, where it stands: `item.md` and the topic's `docs/`. Never a file under the item folder.
  - **Evidence** — `evidence/`: a file that shows what happened, saved right after it happened and never overwritten by a re-run. The test record (`test-run.md`, the case table with its results), `logs-<run>/`, `shots-<run>/`, captured payloads, saved inputs and outputs, a PR review doc with its verified findings, the evidence page.
  - **Work files** — `work/`: everything else the work leaves. Build and fix notes, a design note, runner scripts, a patch, binaries (`work/bin/`), scratch exports, half-done drafts. A work file can explain or reproduce the evidence, but it proves nothing by itself.

  A file that fits no kind is not kept. A re-run writes new evidence beside the old (`logs-<run>-2/`), never over it. A `git worktree` is the one run file that stays outside the board, in `.workspace/.wt/<name>`.
- **A done item needs evidence, not work files.** It has files under its `evidence/`, or an `evidence:` path to where they are (a block's shared `../evidence/<area>`, say). `check` fails a done item with neither. It trusts that `evidence/` holds only evidence, so a note or a script put there makes `check` pass on nothing.
- **Folders made before 2026-10-12 mix evidence and work files under `evidence/`.** Leave them as they are. When you pick such an item up again, put each new file where its kind goes.
- **The topic's `docs/` folder stays the source of what an item is**; the board holds only where it stands. The `rows` line points from the item to its plan heading.

## Statuses

`backlog` (not specified), `specified` (brief and design ready, nobody building), `building`, `built` (the gate is green, waiting for review or test), `testing` (landed on the served tree, cases running), `blocked` (needs a ruling, a permission or a person; the log line names which), `done` (verified, proof in place), `dropped` (will not be done: ruled `spec`, `known`, `wontfix`, a duplicate; the log line says why).

A defect skips `specified` as a rule. Built is not tested and tested is not done: `docs/agents/definition-of-done.md` owns what each step needs.

## Commands

`scripts/board.py` finds the board by walking up from the cwd to `.workspace/board`; `--root <dir>` or `BOARD=<dir>` overrides.

| Command | Does |
| --- | --- |
| `ls [topic] [--status s] [--kind k] [--all]` | one line per open item: status, topic, id, kind, title, owner; `done` and `dropped` stay hidden unless `--all` or `--status` names them |
| `find <word>...` | the items whose id, title, fields or log hold every word, same one-line form |
| `show <id>` | prints the item file |
| `add <topic> <block> <id> --title T [--kind defect --fixes <id>] [--rows <path>] [--size S] [--jira KEY] [--pr URL] [--status s --owner x --note t] [--evidence <path>]` | creates the item at `backlog`, or straight at `--status` with its owner; writes a stub `topic.md` or `block.md` when missing, for you to fill |
| `mv <id> <status> [--owner x] [--note t] [--pr URL]` | sets the status and `since`, adds the PR url when given, appends the log line, rebuilds the view |
| `land <sha> <id>...` | records the commit, sets `testing` unless the item is `done` |
| `view` | rebuilds the `_status/` links |
| `json` | every item as a JSON list, for a tool or a UI |
| `check` | exit 1 on a bad status or kind, a duplicate id, a done item with no evidence, or a folder with no `item.md` |

An id that more than one block uses: `show`, `mv` and `land` take `<block>/<id>`, `<topic>/<id>` or `<topic>/<block>/<id>`.

## Rules

- **A status changes only through `mv` or `land`**, never by editing the line. The log line it writes is the history; put the reason in `--note`.
- **Every piece of work is an item before it starts, in every mode** — a solo session as much as a crew. A ticket, a plan item, a defect, a PR review, a firefighting repro, a doc change, an investigation: `add` it where the plan has no item yet, then `mv <id> building --owner <session>` before the first edit. The topic is the last segment of its `docs/` path; the block is the plan's block, or `adhoc` when the work has no plan (a review, a repro, a one-off). In a crew the leader runs `add` for the run's items before the first brief, and each defect is added as it is found (`add --kind defect --fixes <id>`); any member runs `mv` on its own item. Work with no item has no owner and is not started.
- **Move it as the work moves, and it is part of done**: `built` at the gate, `testing` on a land, `blocked` with the reason, `dropped` with the ruling, `done` only with the evidence in the item's `evidence/`. `docs/agents/definition-of-done.md` names the board state each section needs; a hand-over with an item left at `building` or `built` and no owner is not done.
- **A `done` needs its evidence in place first**: the files under `evidence/`, or the `evidence:` path. `check` is the gate; run it before a park or a report.
- **Read the board through the script only**: `ls` for what is open, `find <words>` to look something up, `show <id>` for one item. Never `cat` a whole topic folder or `_status/` into your context; one `ls` is a screen. A person uses `ls _status/<status>` in the folder.
- **`_status/` is generated**, a link per item under its status folder; never edit it, never treat it as the truth: the truth is each `item.md`. It stays out of git with every `evidence/`, `work/` and `runs/` folder.
- **A crew keeps no board of its own.** Its items live here; its own files (`README.md`, log, briefs, catches, `now` files) live in `<topic>/runs/<crew>/` per `docs/agents/crew.md`.

## Self-check

`sh scripts/test_board.sh` drives every command on a temp board and prints `ok` or `FAIL` per check.
