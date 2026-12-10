---
type: Development Plan
---
# SQLite board work items

This page is the split of each SQLite board work block into work items, with each item's input, work, done check and order inside its block.

The blocks are in [2-work-blocks.md](2-work-blocks.md). The line ids are from [1-acceptance-checklist.md](1-acceptance-checklist.md). The design is in [sqlite-board.md](../technical-specs/sqlite-board.md).

## Block 1: Store

Lanes: 1.1 starts on day one; 1.2 runs after it.

### 1.1 The database, the query module and the commands

- **Input.** The design sections "Layout on disk", "Schema", "Statuses and reasons" and "Commands". `~/workspace/agents/parts/board/skills/board/scripts/board.py` as it is: `find`, `set_status`, `has_evidence`, `holds_proof`, `land`, `pr_state`, `cmd_prs`, `dump`, `page` and the argument parser. `scripts/test_board.sh` as it is. The parallel-write measure in `~/workspace/agents/parts/board/docs/board-reference.md`.
- **Work.** `scripts/boardq.py`: the DDL of the tables, the status table with its reasons and its open set, `connect(root)` that creates the database on first write and sets `busy_timeout`, and the queries behind `ls`, `find`, `show`, `json`, `prs` and the gate. `scripts/board.py`: `add`, `mv`, `log`, `land`, `prs`, `ls`, `find`, `show` and `json` on the rows, `mv --reason` and `add --reason`, the hyphen form of a status, the evidence rule on `done` with no reason, `land` to `in review` with reason `testing`, `prs` on `in review` with no reason; `view` writes today's `assets/board.html` from the rows dumped to JSON and no `_status/`; `locked()` and every `item.md` read and write go. `scripts/test_board.sh` drives every command on a temp database, with three background loops of 100 `mv` as the parallel check. The script's docstring and the usage line name the new store.
- **Done when.** `sh scripts/test_board.sh` prints only `ok` lines, with these among its checks: `add` writes a row and no `.md` file; `add` with an id another block or topic holds exits 1 naming where; `mv x dropped` exits 1 naming the statuses; `mv x done --reason nonsense` exits 1 naming the reasons of `done`; `mv x in-progress` stores `in progress`; `mv x done` with no evidence exits 1 and leaves the row as it was; `mv x done --reason "wont do"` exits 0; `land` sets `in review` and reason `testing`; `ls` hides `done`; `ls --stale 7` lists only the open statuses; `show` prints the fields and the log; three loops of 100 `mv` end with 300 log rows; `view` writes `board.html` for a root under `.workspace/`. `uvx ruff format --check` and `uvx ruff check` pass on the scripts.
- **Runs after.** nothing.
- **Decided here.** The `ls` line keeps its column order and shows the reason behind the status as one word, `status/reason`, so `awk` columns hold.

### 1.2 `check` and `rm`

- **Input.** The design sections "Commands" and "Layout on disk". `faults` in `board.py` as it is on 2026-11-04. `boardq.py` from 1.1.
- **Work.** `faults` reads the rows and walks the folders: a status or reason outside the table, a `done` with no reason and no evidence, an `evidence:` path at a park card, a folder under the root with no row, an `evidence` or `work` folder outside `artifacts/`, a `fixes` target missing as `warn`; the duplicate-id and id-versus-folder faults go. `rm <topic>` deletes the topic's rows in one transaction and prints the folder. The `ls` fault count stays. `test_board.sh` gets a check per fault and one for `rm`.
- **Done when.** `sh scripts/test_board.sh` prints only `ok` lines, with a check per fault in S4 and one showing `rm t` leaves no row of topic `t` and prints its folder path.
- **Runs after.** 1.1.

## Block 2: Page

Lanes: 2.1 starts once 1.1 exists; 2.2 runs after it.

### 2.1 The PyScript page, replaced by 2.2

- **Input.** The design section "The board page". `assets/board.html` as it is: the tokens, the layout, the filters, the card, the detail, the prompt text, the theme switch. `boardq.py` from 1.1. PyScript 2026.7.3 at `https://pyscript.net/releases/2026.7.3/`. The `ui-check` and `frontend-design` skills. The headless Chrome run of 2026-11-04 that proved PyScript loads from a `file://` page.
- **Work.** `assets/board.html` keeps its stylesheet and theme script, loads `core.css` and `core.js` from the CDN, and holds the markers for the base64 database, `boardq.py` and `page.py`. `assets/page.py` writes the bytes into Pyodide's filesystem, opens them with `sqlite3`, runs the `ls` query of `boardq.py` with `--all`, and builds the columns, cards, detail, filters, url query, `localStorage` state, stale mark, prompt text and copy button through `pyscript.document`. `view` in `board.py` fills the markers and writes the file atomically; `url` is unchanged. A loading line stands in the board area until the page code runs. The prompt text names the new statuses.
- **Done when.** On a temp database with items in every status, `board.py view` then headless Chrome with `--dump-dom` on the `file://` url shows a column per status with the cards, a reason tag on a reasoned card, and the detail with its log after a click; `?topic=t&q=word&defects=1&closed=1` filters the cards; `grep -c pyscript.net board.html` is at least 1 and `grep -c __BOARD_` is 0; the `ui-check` pass on light and dark finds no fault; the page opened with the network off shows the loading line and no traceback in the console.
- **Runs after.** nothing in this block; 1.1 across blocks.
- **Decided here.** The theme switch stays JavaScript.

### 2.2 The page in JavaScript from the embedded rows

- **Input.** The design section "The board page". The markdown board's template at `alteos` commit `ca4ac9c`'s `assets/board.html`. The measured opens of 2.1: 1.0 s warm, 3.3 s cold, 0.85 s of it Pyodide's boot; a MicroPython page 0.05 s warm but with no `sqlite3`; the `file://` rule that keeps the workspace's `.py` files out of reach.
- **Work.** `assets/board.html` is the markdown board's template with the new hues, `done` as the one closed status, the reason tag on a card, the `on hold` note, the item folder link in place of `item.md`, the prompt text naming the new statuses, and the status badge with its reason. `view` fills `__BOARD_DATA__` with `root`, `jira`, `statuses`, `open` and `boardq.dump`. `assets/page.py` goes. `test_board.sh` checks the JSON and that the page loads nothing from the network; `test_page.sh` renders through agent-browser.
- **Done when.** P1, P2, P3, P4 and P5 as the checklist states them; `test_board.sh` and `test_page.sh` print only `ok` lines.
- **Runs after.** 2.1.
- **Decided here.** The page embeds rows, not the database bytes.

## Block 3: Migration

Lanes: 3.1 starts once 1.1 exists; 3.2 and 3.3 run after it, beside each other.

### 3.1 The `migrate` command

- **Input.** The design sections "Statuses and reasons" (the mapping table) and "Migration". `read`, `items`, `dump` and the log-line shape of the old `board.py` at `alteos` commit `ca4ac9c`. `boardq.py` from 1.1. A copy of the `alteos` board (690 items on 2026-11-04) and of the `self` board.
- **Work.** `migrate` in `board.py`: refuses a root holding `board.db`; reads every `topic.md`, `block.md` and `item.md` under the root with the old `read`; renames each id held by more than one item to `<topic>.<id>` and moves its folder; inserts the rows with the mapped status and reason, the block folder name on the block row; parses each log line into a log row with its date, mapped status, reason, owner and note; prints the counts. A driver, `scripts/test_migrate.sh`, builds a markdown board with every retired status, each `dropped` ruling word, a ticket on its topic and one id held in more than one topic, migrates it, and diffs the mapped old `json` against the new `json`.
- **Done when.** `sh scripts/test_migrate.sh` prints only `ok` lines; on a copy of the `alteos` board, `migrate` prints counts equal to the folder counts, and `diff` of the old script's `json` mapped by the table against the new `json` is empty.
- **Runs after.** nothing in this block; 1.1 across blocks.
- **Decided here.** A log line with no `(owner)` keeps an empty owner; a log line whose status word is not in the mapping keeps the word in `note` with an empty status.

### 3.2 Migrate the `alteos` board

- **Input.** 3.1, 1.2 and 4.1. The design section "Git". `alteos/.gitignore` lines 1 to 13 as they are on 2026-11-04. `sqlite3` on `PATH`.
- **Work.** Run `migrate` on `.workspace/board/`, the `json` diff and `check`. `.gitignore`: keep `.workspace/board/.jira-site` and `.workspace/board/board.db`, ignore the rest of the board. `.gitattributes`: `.workspace/board/board.db diff=sqlite3`; `git config diff.sqlite3.textconv "sh -c 'sqlite3 \"\$0\" .dump'"`. `git rm -r` every `.md` file under the board and `_status/`. One commit `chore(board): migrate the board to board.db [DPT-0]`.
- **Done when.** M2 as the checklist states it, and `board.py ls` prints the items `ls` printed before the migration, mapped.
- **Runs after.** 3.1.

### 3.3 Migrate the `self` board

- **Input.** 3.1 and 1.2. `self/.workspace/board/` as it is.
- **Work.** Run `migrate` with `--root`, the `json` diff and `check`; remove every `.md` file under the board and `_status/`.
- **Done when.** M3 as the checklist states it.
- **Runs after.** 3.1.

## Block 4: Consumers

Lanes: 4.1 starts once 1.1 exists; 4.2 and 4.3 run beside each other once 3.2 and 3.3 are done.

### 4.1 Hooks and scripts read the database

- **Input.** The design table "Files that read or write the board". `~/workspace/agents/parts/board/hooks/board-gate.py` as it is: `meta`, the glob over `item.md`, `OPEN`. `hooks/tests/test_board_gate.sh` line 20. `skills/tauri-builds/scripts/stale-targets.sh` lines 24 and 25. `hooks/tests/dod-gate/run.sh`. `boardq.py` from 1.1.
- **Work.** `board-gate.py` opens `board.db` read-only with `sqlite3` and asks for an item whose `id` or `jira` is the key at `in progress` or `in review`; a board folder with no database gates nothing. `test_board_gate.sh` names an `artifacts/` path as the board file never gated and adds a case for an item at `in review`. `stale-targets.sh` reads the status through `board.py show` on the id the path gives.
- **Done when.** C1 and C2 as the checklist states them, and in a fresh `alteos` session on a worktree whose branch carries a ticket key with no open item, a Write is refused with the gate's text naming `in progress`.
- **Runs after.** nothing in this block; 1.1 across blocks.

### 4.2 The shared rules, skills and docs

- **Input.** The design table "Files that read or write the board", the rows under `~/workspace/agents`. The `writing` skill's `references/rules-for-agents.md`. `skills/board/SKILL.md` as it is.
- **Work.** `skills/board/SKILL.md` describes the layout, the schema in words, the statuses with their reasons, the commands and the rules of the design, with `migrate` and `rm` in the table and the self-check naming `test_migrate.sh`. `rules.md`, `docs/definition-of-done.md`, `docs/doc-rules.md`, `agents/tester.md`, `skills/park/SKILL.md`, `skills/intake/SKILL.md`, `skills/repos-sync/SKILL.md`, `skills/manual-test/references/workflow.md`, `skills/writing/references/checklist.md` and `README.md` name the new statuses and the database where they named a retired status, `item.md` or `_status/`.
- **Done when.** The grep of C3 over `~/workspace/agents` hits only `docs/board-reference.md`; every driver under `hooks/tests/` and `skills/*/scripts/test_*.sh` passes.
- **Runs after.** 3.2 and 3.3 across blocks.

### 4.3 The `alteos` and `self` workspace files

- **Input.** The design table "Files that read or write the board", the rows under `alteos` and `self`. The Alteos `writing` skill.
- **Work.** `alteos/.claude/skills/jira-pick/SKILL.md`, `firefighting/SKILL.md`, `pr-land/SKILL.md`, `pr-create/SKILL.md`, `sbox-digest/SKILL.md`, `alteos/.claude/docs/README.md` and `self/CLAUDE.md` name the new statuses where they named a retired one.
- **Done when.** The grep of C3 over `alteos/.claude`, `alteos/CLAUDE.md`, `alteos/.claude/docs`, `self/.claude`, `self/CLAUDE.md` and `self/.claude/docs` hits only the mapping table of the design.
- **Runs after.** 3.2 and 3.3 across blocks.

## Coverage

Every line of [1-acceptance-checklist.md](1-acceptance-checklist.md) still lands in the block that owns it in [2-work-blocks.md](2-work-blocks.md); the items only divide that block's work. The checklist has 21 lines; all 21 are claimed, and none is shared.

| Source line | Claimed by | Shared? | Where each half lives |
| --- | --- | --- | --- |
| S1 | 1.1 | no | |
| S2 | 1.1 | no | |
| S3 | 1.1 | no | |
| S4 | 1.2 | no | |
| S5 | 1.2 | no | |
| S6 | 1.1 | no | |
| S7 | 1.1 | no | |
| T1 | 1.1 | no | |
| T2 | 1.1 | no | |
| T3 | 1.1 | no | |
| P1 | 2.2 | no | |
| P2 | 2.2 | no | |
| P3 | 2.2 | no | |
| P4 | 2.2 | no | |
| P5 | 2.2 | no | |
| M1 | 3.1 | no | |
| M2 | 3.2 | no | |
| M3 | 3.3 | no | |
| C1 | 4.1 | no | |
| C2 | 4.1 | no | |
| C3 | 4.2, 4.3 | yes | the shared tree in 4.2; the `alteos` and `self` trees in 4.3 |
