# agents

The shared Claude Code setup for every workspace under `~/workspace`. A rule, a skill or a runbook that does not name one workspace lives here once, and each workspace links to it.

`alteos/` and `self/` are wired today.

## What is in here

| Path | Holds | How a workspace gets it |
| --- | --- | --- |
| `rules.md` | The standing rules both workspaces apply every session, plus how to write a rule and where a new one goes | a `SessionStart` hook in the workspace's `.claude/settings.json` `cat`s it into every session |
| `hooks/` | `comment-length.py`, the comment cap on every code write, and `no-counting.py`, the counting rule on every markdown write and after every shell command that wrote one; each states its rule once per session | `wire.sh` adds both to the workspace's `.claude/settings.json` |
| `skills/planning-work/` | Splitting a scope into work blocks, items and one build order, plus the `business-specs` job: `SKILL.md` (the pipeline and the laws) and one `references/` file per job | the whole directory is symlinked into `.claude/skills/` |
| `skills/verify-a-claim/` | Proving or refuting a claim somebody handed you, and hunting for what a change broke around it | the whole directory is symlinked into `.claude/skills/` |
| `skills/park/` | Parking a topic — the prompt that carries it into a fresh session | the whole directory is symlinked into `.claude/skills/` |
| `skills/writing/references/` | The review persona, the checklist, the plainness recipe | symlinked into `.claude/skills/writing/references/` |
| `skills/manual-test/` | Every testing rule: `SKILL.md` (the gate and the routing), `references/workflow.md` (the three-phase runbook), `references/browser.md` plus `scripts/` (driving a real browser without taking the user's screen) | `references/` and `scripts/` are symlinked into `.claude/skills/manual-test/`; the workspace owns its `SKILL.md`, or symlinks the shared one when it has no deltas |
| `skills/create-interactive-page/` | Building a plan, findings or write-up as an interactive HTML page, published as an Artifact so a link can be shared: the page shape, side-by-side before/after diagrams, the SVG mechanics that fail silently, and `scripts/audit-artifact.mjs` — the headless render check | the whole directory is symlinked into `.claude/skills/` |
| `docs/doc-rules.md`, `docs/pr-workflow.md` | The two doc-and-PR runbooks | the workspace's `docs/agents/<name>.md` reads it first, then adds its own deltas — or symlinks it when there are none |
| `docs/mermaid-diagrams.md`, `docs/plain-english-example.md`, `docs/tauri-startup-time.md`, `docs/claude-code/` | Notes with nothing workspace-specific in them | symlinked into `docs/agents/` |
| `wire.sh` | Creates every symlink above for one workspace | `agents/wire.sh <workspace>` |

## What never comes here

- `.claude/settings.json` and `settings.local.json` — permissions and hooks stay per workspace.
- A workspace's `CLAUDE.md`, its `docs/agents/README.md`, and the `SKILL.md` of the `writing` skill — those are routers into workspace paths. A workspace that adds testing rules of its own writes its own `manual-test/SKILL.md` too, reading the shared one as its base.
- A skill only one workspace uses: `pr-review` and `confluence-write` stay in `alteos`.

## Adding a workspace

```sh
agents/wire.sh <workspace-dir>
```

`wire.sh` adds the `SessionStart` hook and the `../agents` read permission to that workspace's `.claude/settings.json`. Then give it `docs/agents/{doc-rules,pr-workflow}.md` that read the base first and hold only its own deltas. `wire.sh` symlinks the shared `manual-test/SKILL.md` for you; replace it with a real file — reading the shared one as its base — only once the workspace has testing rules of its own.

## Adding or changing a rule

The test is in `rules.md`, section "Where a new rule goes": a rule that names no single workspace's repo, service, tracker, env or stack belongs here, and nowhere else. A rule that names one belongs in that workspace. Never both.
