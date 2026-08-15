# agents

The shared Claude Code setup for every workspace under `~/workspace`. A rule, a skill, a subagent or a runbook that does not name one workspace lives here once, and each workspace links to it.

`alteos/` and `self/` are wired today.

## What is in here

| Path | Holds | How a workspace gets it |
| --- | --- | --- |
| `rules.md` | The standing rules both workspaces apply every session, plus how to write a rule and where a new one goes | a `SessionStart` hook in the workspace's `.claude/settings.json` `cat`s it into every session |
| `agents/engineer.md`, `agents/pm.md` | The generic body of each subagent | the workspace's `.claude/agents/<name>.md` reads it first, then adds its own deltas |
| `references/pm-job-*.md` | One file per `pm` job | symlinked into `.claude/references/` |
| `skills/writing/references/` | The review persona, the checklist, the plainness recipe | symlinked into `.claude/skills/writing/references/` |
| `skills/manual-test/` | Every testing rule: `SKILL.md` (the gate and the routing), `references/workflow.md` (the three-phase runbook), `references/browser.md` plus `scripts/` (driving a real browser without taking the user's screen) | `references/` and `scripts/` are symlinked into `.claude/skills/manual-test/`; the workspace owns its `SKILL.md`, or symlinks the shared one when it has no deltas |
| `docs/doc-rules.md`, `docs/pr-workflow.md` | The two doc-and-PR runbooks | the workspace's `docs/agents/<name>.md` reads it first, then adds its own deltas — or symlinks it when there are none |
| `docs/mermaid-diagrams.md`, `docs/plain-english-example.md`, `docs/tauri-startup-time.md`, `docs/claude-code/` | Notes with nothing workspace-specific in them | symlinked into `docs/agents/` |
| `wire.sh` | Creates every symlink above for one workspace | `agents/wire.sh <workspace>` |

## What never comes here

- `.claude/settings.json` and `settings.local.json` — permissions and hooks stay per workspace.
- A workspace's `CLAUDE.md`, its `docs/agents/README.md`, and the `SKILL.md` of the `writing` skill — those are routers into workspace paths. A workspace that adds testing rules of its own writes its own `manual-test/SKILL.md` too, reading the shared one as its base.
- A skill only one workspace uses: `pr-review`, `digest` and `confluence-posting` stay in `alteos`, `pm-workflow` stays in `self/source/passman`.

## Adding a workspace

```sh
agents/wire.sh <workspace-dir>
```

`wire.sh` adds the `SessionStart` hook and the `../agents` read permission to that workspace's `.claude/settings.json`. Then give it a `.claude/agents/*.md` and `docs/agents/{doc-rules,pr-workflow}.md` that read the base first and hold only its own deltas. `wire.sh` symlinks the shared `manual-test/SKILL.md` for you; replace it with a real file — reading the shared one as its base — only once the workspace has testing rules of its own.

## Adding or changing a rule

The test is in `rules.md`, section "Where a new rule goes": a rule that names no single workspace's repo, service, tracker, env or stack belongs here, and nowhere else. A rule that names one belongs in that workspace. Never both.
