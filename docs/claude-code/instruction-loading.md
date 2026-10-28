---
type: Reference
---
# How Claude Code loads standing instructions

This page is a reference on how Claude Code 2.1.310 puts standing instructions, hook output and skills into a session and a subagent, and where each one fails quietly. Each row was read at its source or run on this machine on 2026-10-24; the probe records are on the alteos board item `agents/investigation/setup-audit`.

## Instruction files

| Fact | Source |
| --- | --- |
| A `CLAUDE.md` line `@../path` imports a file outside the project, after a one-time "Allow external CLAUDE.md file imports?" dialog per project. The dialog opens with "No, disable external imports" selected; choosing it disables imports for that project for good. Until a "Yes", a session, headless or not, loads the `CLAUDE.md` without the import and says nothing. | [memory: import additional files](https://code.claude.com/docs/en/memory#import-additional-files); our pty and headless probes |
| The choice is stored per project path in `~/.claude.json` (`hasClaudeMdExternalIncludesApproved`), so a session started in a subfolder or a worktree is a project of its own and asks again. | our probes |
| Files in `~/.claude/rules/` and imports in `~/.claude/CLAUDE.md` load in every project with no dialog. | [memory: share rules across projects](https://code.claude.com/docs/en/memory#share-rules-across-projects-with-symlinks) |
| A non-fork subagent loads the whole `CLAUDE.md` hierarchy, imports included; the built-in Explore and Plan agents and an agent with `omitClaudeMd` do not. `SessionStart` hook output never reaches a subagent; `SubagentStart` `additionalContext` does. | [sub-agents: what loads at startup](https://code.claude.com/docs/en/sub-agents#what-loads-at-startup); a `researcher` probe listed `agents/rules.md` among its instructions |
| After compaction, the project-root `CLAUDE.md`, unscoped rules and auto memory are read again from disk; text a hook added is summarized, and only a `SessionStart` hook that matches `compact` (or has no matcher) runs again. | [context window: what survives compaction](https://code.claude.com/docs/en/context-window#what-survives-compaction) |
| `CLAUDE.md` arrives as a user message after the system prompt; when files contradict each other, Claude may pick one arbitrarily. | [memory: Claude isn't following my CLAUDE.md](https://code.claude.com/docs/en/memory#claude-isnt-following-my-claude-md) |

## Hooks

| Fact | Source |
| --- | --- |
| Each `additionalContext` or plain-stdout string is capped at 10,000 characters per hook; past it, Claude gets a file path and a 2,000-character preview. | [hooks: JSON output](https://code.claude.com/docs/en/hooks#json-output) |
| On `PreToolUse`, exit 2 blocks the tool call. `python3` on a missing script exits 2, so a command `python3 "<path>"` whose file was renamed blocks every call it matches. The missing-file carve-out covers only `Stop`, `SubagentStop`, `TaskCompleted` and a plugin's `UserPromptSubmit`. | [hooks: exit code 2 per event](https://code.claude.com/docs/en/hooks#exit-code-2-behavior-per-event); our run |
| An edit to `.claude/settings.json` or `.claude/settings.local.json` applies to running sessions: the output style dropped mid-session when it was removed from `settings.local.json`, and a rewired hook command fired in the same session. | this session |

## Skills

| Fact | Source |
| --- | --- |
| The skill listing is capped at `skillListingBudgetFraction` of the context window (default `0.01`, about 30,000 characters on a 1M window here). Past it, every name stays and the least-invoked skills lose their descriptions, so the model cannot match them. | [skills: descriptions cut short](https://code.claude.com/docs/en/skills#skill-descriptions-are-cut-short); alteos listings capped at 29,939–29,993 characters |
| `disable-model-invocation: true` takes a skill or command out of the listing; the person still runs it by `/name`. | [skills: control who invokes a skill](https://code.claude.com/docs/en/skills#control-who-invokes-a-skill); our probe |
| A `.claude/commands/<name>.md` file is the older form of a skill: it makes the same `/<name>`, takes the same frontmatter except `name` and `paths`, and holds no supporting files; a skill with the same name wins over it. | [skills: choose where skills load](https://code.claude.com/docs/en/skills#choose-where-skills-load) and [skills: resolve skills that share a name](https://code.claude.com/docs/en/skills#resolve-skills-that-share-a-name), read 2026-10-29; our listing probe after the move |
| `skillOverrides` does not apply to plugin skills. | [skills: override skill visibility](https://code.claude.com/docs/en/skills#override-skill-visibility-from-settings) |

## Git instructions

| Fact | Source |
| --- | --- |
| `includeGitInstructions: false` (or `CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS=1`) removes the built-in commit and PR text from the Bash tool description, the git status snapshot and the `Co-Authored-By` attribution reminder. | [settings: includeGitInstructions](https://code.claude.com/docs/en/settings-reference#includegitinstructions); our headless probe |
