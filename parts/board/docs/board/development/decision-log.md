---
type: Development Plan
---
# SQLite board decision log

This page is the dated log of the SQLite board design decisions.

- **2026-11-04**: The board's topics, blocks, items and log live in one `board.db`; the run files stay files under `artifacts/`. No `item.md`, `block.md`, `topic.md` or `_status/`.
- **2026-11-04**: The statuses are `todo`, `on hold`, `in progress`, `in review` and `done`, each with an optional reason from a fixed list; `done` with a reason needs no evidence.
- **2026-11-04**: `board.html` renders through PyScript on Pyodide from its CDN, with the database bytes, `boardq.py` and `page.py` inlined by `view`; no web server.
- **2026-11-04**: `alteos` tracks `board.db` in git with a `sqlite3 .dump` textconv for `git diff`; `self` has no git repo.
- **2026-11-04**: The queries live in one module, `boardq.py`, shared by the script and the page.
- **2026-11-04**: `view` keeps writing today's JavaScript page from the database rows until the PyScript page replaces the template.
- **2026-11-04**: The journal mode is the default rollback journal, so the tracked database is one file.
- **2026-11-04**: An item id is unique across the board. `migrate` renames each id held by more than one item to `<topic>.<id>` with its folder; a new plan row is added as `<topic>.<row>`.
- **2026-11-04**: `ls` prints `status/reason` as one word; `topic <topic>` prints a topic's fields and blocks; a board folder with no `board.db` gates nothing.
- **2026-11-04**: The page driver waits for the rendered columns through agent-browser instead of a Chrome virtual-time budget.
- **2026-11-04**: `board.html` renders in its own JavaScript from the rows `view` embeds as JSON; the PyScript page is withdrawn, since a `file://` page cannot run the workspace's `.py` files and Pyodide's boot was 0.85 s warm.
- **2026-11-04**: Every run file moves under `.workspace/board/artifacts/<topic>/`, and an item's folder holds its run files directly, its proof in `evidence/`. The board root holds only `board.db`, `.jira-site` and `artifacts/`. A folder under a topic or block with no row only warns, since a topic's or block's shared run files sit beside its item folders.
- **2026-11-20**: The item detail shows the item's evidence, other artifacts and docs inline, from one script per item and per doc under `.workspace/board-detail/`, which `boarddetail.py` rewrites on each board write only where a file's size or mtime changed. Embedding them in `board.html` was ruled out, since the alteos artifacts held 3.3 GB and 137 MB of small text files; a local server was ruled out, since the page stays a `file://` link with nothing to run. A `file://` page cannot `fetch` a file, but it can load a `<script>`, an `<img>` and an `<iframe>`. The first build on alteos took 5 s and wrote 190 MB; a later write takes 0.5 s.
- **2026-11-28**: The item detail reads no generated file, and `.workspace/board-detail/` is gone (user ruling). `board.html` carries each item's file list, at most 100 files of its folder, and an evidence path outside the item folder is listed once, at most 100 files too, for every item that names it, and the page shows the picked file from the workspace itself, text in a sandboxed frame. This gives up rendered markdown, indented JSON, the CSV table, the plan row's own section and a log's tail. Chrome saves YAML, CSV, TSV and archives from a `file://` frame instead of showing them (headless run, 2026-11-28), so the page names those with their path, and the sandbox stops any other download. The removed folders held 255 MB on alteos and 578 MB on self; `board.html` grew from 2.2 MB to 2.8 MB on alteos and from 2.3 MB to 3.3 MB on self.
- **2026-12-09**: A move to `done` keeps only the item's evidence and what can be reused, and sweeps the rest of its folder into the Trash, with the keep and sweep kinds as the user approved them (user ruling). The sweep runs at the move itself, not a later pass. `prune` still takes screenshots of work done 7 days ago, `evidence/` included, since the harder clean of topics no longer visited is its job (user ruling).
- **2026-12-11**: The done sweep, `prune --yes` and the removal of an idle topic's folder delete for good, with no copy in the Trash (user ruling). This replaces the Trash move of 2026-12-09. A file deleted by mistake no longer comes back, so the keep rules are the only guard.
- **2026-12-10**: `board.html` stays read-only: no button closes an item from the page (user ruling). A `file://` page cannot run a script by itself. A local server (`board.py serve`, built and reverted as `7eda0b8`) was refused, since the person wants no server. A custom link scheme handled by a small registered macOS app was also declined; it would show Chrome's open prompt on every click and give the page no answer back.
