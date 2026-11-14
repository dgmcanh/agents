---
type: Reference
---
# How Claude Code loads standing instructions

This page is a reference on how Claude Code 2.1.310 puts standing instructions, hook output and skills into a session and a subagent, and where each one fails quietly. Each row was read at its source or run on this machine on 2026-10-24, or on 2026-10-30 where it says so; the probe records are on the alteos board items `agents/investigation/setup-audit` and `agents/investigation/setup-audit-2026-10-30`.

## Instruction files

| Fact | Source |
| --- | --- |
| A `CLAUDE.md` line `@../path` imports a file outside the project, after a one-time "Allow external CLAUDE.md file imports?" dialog per project. The dialog opens with "No, disable external imports" selected; choosing it disables imports for that project for good. Until a "Yes", a session, headless or not, loads the `CLAUDE.md` without the import and says nothing. | [memory: import additional files](https://code.claude.com/docs/en/memory#import-additional-files); our pty and headless probes |
| The choice is stored per project path in `~/.claude.json` (`hasClaudeMdExternalIncludesApproved`), so a session started in a subfolder or a worktree is a project of its own and asks again. | our probes |
| Files in `~/.claude/rules/` and imports in `~/.claude/CLAUDE.md` load in every project with no dialog. | [memory: share rules across projects](https://code.claude.com/docs/en/memory#share-rules-across-projects-with-symlinks) |
| A `.claude/rules/` file with `paths:` loads when the session reads or writes a matching file, a new file included. In 2.1.330 a symlink there does not load, whether it points to a file or a folder, even in a trusted workspace with the target folder added; the docs above say a symlink works. So a shared rule stays a hook, such as `hooks/ui-rules.py`. | our headless probes, 2026-11-23 |
| A non-fork subagent loads the whole `CLAUDE.md` hierarchy, imports included; the built-in Explore and Plan agents and an agent with `omitClaudeMd` do not. `SessionStart` hook output never reaches a subagent; `SubagentStart` `additionalContext` does. | [sub-agents: what loads at startup](https://code.claude.com/docs/en/sub-agents#what-loads-at-startup); a `researcher` probe listed `agents/rules.md` among its instructions |
| After compaction, the project-root `CLAUDE.md`, unscoped rules and auto memory are read again from disk; text a hook added is summarized, and only a `SessionStart` hook that matches `compact` (or has no matcher) runs again. | [context window: what survives compaction](https://code.claude.com/docs/en/context-window#what-survives-compaction) |
| `CLAUDE.md` arrives as a user message after the system prompt; when files contradict each other, Claude may pick one arbitrarily. | [memory: Claude isn't following my CLAUDE.md](https://code.claude.com/docs/en/memory#claude-isnt-following-my-claude-md) |

## Hooks

| Fact | Source |
| --- | --- |
| No hook input carries the session's context usage, and no built-in reminder tells the model; the status line gets `context_window`, but its output goes to the terminal. A hook reads the last usage from `transcript_path`, which `../agents/hooks/context-watch.py` does. | [hooks](https://code.claude.com/docs/en/hooks), [statusline](https://code.claude.com/docs/en/statusline), read by a research subagent 2026-11-04 |
| Each `additionalContext` or plain-stdout string is capped at 10,000 characters per hook; past it, Claude gets a file path and a 2,000-character preview. | [hooks: JSON output](https://code.claude.com/docs/en/hooks#json-output) |
| On `PreToolUse`, exit 2 blocks the tool call. `python3` on a missing script exits 2, so a command `python3 "<path>"` whose file was renamed blocks every call it matches. The missing-file carve-out covers only `Stop`, `SubagentStop`, `TaskCompleted` and a plugin's `UserPromptSubmit`. | [hooks: exit code 2 per event](https://code.claude.com/docs/en/hooks#exit-code-2-behavior-per-event); our run |
| On most events a hook that fails or times out lets the action through; `"onFailure": "block"` on a command or http hook makes it refuse instead. The field has no effect on `Stop`, `SubagentStop`, `TaskCompleted` and `TeammateIdle` hooks. | [hooks: block the action when a hook fails](https://code.claude.com/docs/en/hooks#block-the-action-when-a-hook-fails), read 2026-10-30 |
| An edit to `.claude/settings.json` or `.claude/settings.local.json` applies to running sessions: the output style dropped mid-session when it was removed from `settings.local.json`, and a rewired hook command fired in the same session. | this session |

## Skills

| Fact | Source |
| --- | --- |
| The skill listing is capped at `skillListingBudgetFraction` of the context window (default `0.01`, about 30,000 characters on a 1M window here). Past it, every name stays and the least-invoked skills lose their descriptions, so the model cannot match them. | [skills: descriptions cut short](https://code.claude.com/docs/en/skills#skill-descriptions-are-cut-short); alteos listings capped at 29,939–29,993 characters |
| `disable-model-invocation: true` takes a skill or command out of the listing; the person still runs it by `/name`. | [skills: control who invokes a skill](https://code.claude.com/docs/en/skills#control-who-invokes-a-skill); our probe |
| A `.claude/commands/<name>.md` file is the older form of a skill: it makes the same `/<name>`, takes the same frontmatter except `name` and `paths`, and holds no supporting files; a skill with the same name wins over it. | [skills: choose where skills load](https://code.claude.com/docs/en/skills#choose-where-skills-load) and [skills: resolve skills that share a name](https://code.claude.com/docs/en/skills#resolve-skills-that-share-a-name), read 2026-10-29; our listing probe after the move |
| `skillOverrides` does not apply to plugin skills; `user-invocable-only` does take a bundled skill (`dataviz`, `claude-api`), a user skill and a workspace skill out of the listing. | [skills: override skill visibility](https://code.claude.com/docs/en/skills#override-skill-visibility-from-settings); 24 caveman and ponytail overrides left every entry listed, and the 8 others dropped from a headless alteos listing, 2026-11-04 |
| Skills synced from the claude.ai account list under the reserved `anthropic-skills` name; `syncClaudeAiSkills: false` in user, local or managed settings stops loading them. `skillOverrides` applies to them: the one set to `user-invocable-only` was the only synced skill missing from our listing. | [skills: names reserved for synced skills](https://code.claude.com/docs/en/skills#names-reserved-for-synced-skills), [settings: syncClaudeAiSkills](https://code.claude.com/docs/en/settings-reference#syncclaudeaiskills), read 2026-10-30; our listing probe |

## Git instructions

| Fact | Source |
| --- | --- |
| `includeGitInstructions: false` (or `CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS=1`) removes the built-in commit and PR text from the Bash tool description, the git status snapshot and the `Co-Authored-By` attribution reminder. | [settings: includeGitInstructions](https://code.claude.com/docs/en/settings-reference#includegitinstructions); our headless probe |

## Tools

| Fact | Source |
| --- | --- |
| `enableArtifact: false` in any settings file, a project's `.claude/settings.json` or `.claude/settings.local.json` included, turns the `Artifact` tool off for its sessions, and no file turns it back on. A `permissions.deny` of `Artifact` leaves the tool's definition in the request while tool search is on. `enableArtifact: false` drops the definition, 36,592 chars: `/context` showed system tools at 591 tokens after it, and the alteos first request fell from a median of 62,075 tokens to 53,144. A headless `claude -p` session carries no `Artifact` tool at all, so only an interactive session shows it. | [settings: enableArtifact](https://code.claude.com/docs/en/settings-reference#enableartifact), [artifacts: disable artifacts](https://code.claude.com/docs/en/artifacts#disable-artifacts), [prompt caching: denying an entire tool](https://code.claude.com/docs/en/prompt-caching#denying-an-entire-tool), read 2026-10-30; our headless probes |

## Subagents and compaction

| Fact | Source |
| --- | --- |
| Fork mode is on by default from v2.1.302; `"Agent(fork)"` in `permissions.deny` stops forks. A subagent may spawn subagents of its own, up to 3 layers below the main conversation by default; `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1` turns nesting off. | [sub-agents: turn fork mode off](https://code.claude.com/docs/en/sub-agents#turn-fork-mode-off), [sub-agents: let subagents spawn their own](https://code.claude.com/docs/en/sub-agents#let-subagents-spawn-their-own-subagents), read 2026-10-30 |
| `omitClaudeMd: true` in a subagent's frontmatter starts it without the user, project and local `CLAUDE.md` files and what they import; `disallowedTools` removes named tools from what it inherits. A background subagent keeps `Skill` and `Artifact` among its built-in tools. | [sub-agents: frontmatter reference](https://code.claude.com/docs/en/sub-agents#supported-frontmatter-fields), [sub-agents: available tools](https://code.claude.com/docs/en/sub-agents#available-tools), read 2026-10-30 |
| A model on a native 1M window auto-compacts at about 967K tokens; `autoCompactWindow`, `100000` to `1000000`, per model under `modelSettings`, sets a lower point. A top-level `effortLevel` in user settings still applies to Fable 5.1 and Opus 5; Opus 5.5 and later ignore it there. `maxEffortLevel` caps every source of effort, a skill's or subagent's frontmatter included. | [model-config: default auto-compact thresholds](https://code.claude.com/docs/en/model-config#default-auto-compact-thresholds), [settings: effortLevel](https://code.claude.com/docs/en/settings-reference#effortlevel), [settings: maxEffortLevel](https://code.claude.com/docs/en/settings-reference#maxeffortlevel), read 2026-10-30 |
