---
type: Topic Index
---
# Work board

This page indexes the docs about the work board of a wired workspace, `.workspace/board/`: the design of its rebuild on SQLite and its decisions. The `board` skill at `.claude/parts/board/skills/board/` owns how the board is used.

| Doc | What it covers |
| --- | --- |
| [technical-specs/sqlite-board.md](technical-specs/sqlite-board.md) | The design choices the `board` skill does not state: the journal mode, the page, git, the migration, and every file that reads the board. |
| [development/decision-log.md](development/decision-log.md) | The dated design decisions. |
| [known-issues.md](known-issues.md) | The gaps the board ships with by decision: the template's look faults and a migrated log line with no status. |
