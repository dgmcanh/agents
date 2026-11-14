---
type: Topic Index
---
# Work board

This page indexes the docs about the work board of a wired workspace, `.workspace/board/`: the design of its rebuild on SQLite, and the plan that builds it. The `board` skill at `~/workspace/agents/skills/board/` owns how the board is used.

| Doc | What it covers |
| --- | --- |
| [technical-specs/sqlite-board.md](technical-specs/sqlite-board.md) | The design: the layout on disk, the schema, the statuses and their reasons, the commands, the PyScript page, git, the migration, and every file that reads the board. |
| [development/1-acceptance-checklist.md](development/1-acceptance-checklist.md) | What the build makes demonstrable, line by line. |
| [development/2-work-blocks.md](development/2-work-blocks.md) | The work blocks, the seams between them, and their coverage of the checklist. |
| [development/3-work-items.md](development/3-work-items.md) | Each item's input, work, done check and order inside its block. |
| [development/4-build-order.md](development/4-build-order.md) | The order of the items, the lanes, and the graph. |
| [development/decision-log.md](development/decision-log.md) | The dated design decisions. |
| [known-issues.md](known-issues.md) | The gaps the board ships with by decision: the template's look faults and a migrated log line with no status. |
