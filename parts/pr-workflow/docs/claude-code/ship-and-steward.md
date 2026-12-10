---
type: Reference
---
# `/ship` and `/steward` against our PR flow

This page is a reference on what Claude Code's docs say `/ship` and `/steward` do, set beside what our PR flow needs. The docs were read on 2026-11-24, on Claude Code 2.1.331: [ship-command](https://code.claude.com/docs/en/ship-command.md) and [ship-command-troubleshooting](https://code.claude.com/docs/en/ship-command-troubleshooting.md). No session here has run either command, so each row is what the docs state, never what a run showed.

**Ruled 2026-11-24: neither is adopted, with no trial run.** The workspaces' own PR skills stay. An audit or a docs researcher that names `/ship` or `/steward` logs it as left out by this ruling and proposes no trial; it is raised again only when the docs change a row below, naming the row.

`/ship` commits, pushes and opens the pull request, reviews the change with `/code-review`, then starts a watch. `/steward` starts the watch alone. A watch works on failing checks, merge conflicts and review comments, and never merges.

| Our flow needs | What the docs state |
| --- | --- |
| An agent starts it | Only a line the person types starts either command. `claude -p`, a program and a session another session started do not. |
| A stack, a draft, a base other than the default branch, the PR template | `/ship` opens none of these. The docs say to open the pull request yourself, then run `/ship`. They name no setting for the title, the body, the assignee or the reviewers. |
| The harness prompt on `gh pr create` as the ask | `/ship` proceeds with no confirmation prompt. Auto mode's check and `PreToolUse` hooks do not run on its own commit and push. |
| commitlint and Gitleaks on every commit | During a watch, Claude writes its commits and pushes as `git -c core.hooksPath=/dev/null …`, so the repository's git hooks do not run. |
| A watch in a checkout that sets hooks | No watch starts where the project sets a hook that could approve commands, and the docs' example is a `PreToolUse` hook on shell commands in the checkout's `.claude/settings.json`. |
| A handled thread resolved with no reply | A watch answers review comments, resolves threads and re-requests reviews. A message that tells Claude to ask before it replies is a request, and Claude Code does not enforce it. |
| CodeRabbit's comments read | A watch reads the person's comments, those of people with write access, and Claude's bot. Another bot is read only when the command is typed with `+<bot name>`, each time a watch starts. |
| The Jira comment and the Slack message after the PR settles | A watch refuses connectors, `WebFetch` and `WebSearch`. |
| A session that goes on to other work | The watch ends when the session ends or moves to the background, at `/clear`, `/resume` and `/branch`, when a `/loop` starts, when another branch is checked out, and after about seven days. The PR's branch stays checked out in the session's folder. |
| A branch behind its base updated by a merge commit | A watch merges the base branch into the PR branch, and never force-pushes. This matches our rule. |
| Rules for the watch kept in the repository | `.claude/skills/steward/SKILL.md` in the repository's top folder holds instructions the watch follows. The file does not change what Claude Code blocks during a watch. |

`/ship terms` shows what Claude may do during a watch and what limits it.
