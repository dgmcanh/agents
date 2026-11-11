---
name: remove-project
description: >-
  Remove a project from a workspace together with every trace it left — its folder, docs, board
  topic, worktrees, park card, installed app and background jobs, the lines that name it, and
  the memory notes about it. Load it when the user says "remove" with a project path, "remove
  everything related to" a project, "clean up the POC projects", "list me what to remove first", or "the board still
  has items of deleted projects, clean them". Not for a branch or a worktree you made in this
  session — the standing cleanup rule in the shared rules owns those.
---

# Remove a project

## 1. Inventory, change nothing

Find every place first. These are the ones earlier removals missed:

- **The folder and its git state**: `git remote -v`, `git status --short`, `git stash list`, `git worktree list`, and `git log --branches --not --remotes --oneline` for unpushed commits.
- **Lines that name it** in the workspace `CLAUDE.md` (its project table and any note), `docs/`, `.claude/` and the park cards. Grep the project's name over the workspace, skipping `node_modules`, `.git`, `target` and `.build`.
- **The board topic** `.workspace/board/artifacts/<project>/` and worktrees under `.workspace/.wt/` whose repo is the project.
- **`<project>.prompt.md`**, the park card, at the workspace root.
- **Memory notes** in `~/.claude*/projects/<workspace slug>/memory/`, one folder per Claude account, and their `MEMORY.md` lines.
- **What it installed on the machine**: `/Applications/<name>.app`, `~/Library/LaunchAgents`, `/Library/LaunchAgents`, `/Library/LaunchDaemons`, `/Library/Audio/Plug-Ins/HAL`, login items, and a running process.
- **Symlinks pointing into it**, such as `source/<x>` linking to `.workspace/<x>`.
- **A successor project**: when another project replaced it, grep the successor for paths into it (`../<project>`). Docs the successor still needs move into the successor; they are not deleted.

## 2. List it, then wait for go

Show one table: each item, its size, and what is lost forever. Wait for the user's go. Anything lost forever is called out on its own line, and the user decides each one:

- a repo with no remote
- unpushed commits
- an uncommitted diff
- an untracked secret file

The only time you skip the wait is when the user named the exact path and nothing on the list is lost forever.

## 3. Remove

- **Move folders to `~/.Trash/<project>-<YYYY-MM-DD>/`**, never `rm -rf`, so a mistake can be undone.
- **Unload a launchd job before you delete its plist** (`launchctl bootout`), and quit the app before you move it.
- **Edit shared files down to the project's lines only**: its table row, its note, its `MEMORY.md` line.
- **A board topic goes with `board.py rm <topic>`**, then its folder; run `board.py check` after (the `board` skill).
- **Leave the remote repo alone** (GitHub and the like) unless the user asks.

## 4. Report

List what was removed and where it now sits in Trash. Then list what was lost forever, and what you kept and why.
