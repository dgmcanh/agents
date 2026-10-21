# agents

The shared Claude Code setup for every workspace under `~/workspace`. A rule, a skill or a runbook that does not name one workspace lives here once, and each workspace links to it.

`alteos/` and `self/` are wired today.

## What is in here

| Path | Holds | How a workspace gets it |
| --- | --- | --- |
| `rules.md` | The standing rules both workspaces apply every session, plus how to write a rule and where a new one goes | `SessionStart` hooks in the workspace's `.claude/settings.json` run `hooks/load-rules.py` 1 to 3, each printing a chunk under the 10,000-character hook output cap; a single `cat` is cut to a 2 KB preview |
| `hooks/` | `comment-length.py`, the comment cap on every code write; `no-counting.py`, the counting rule on markdown, code comments and outbound text; each of those states its rule once per session. `dod-gate.py`, the Definition of Done at each push, PR and tracker transition, and at a done claim after a code edit; `board-gate.py`, the board item every edit on a ticket branch needs; `git-guard.py`, the git rules; `no-nested-agents.py`, which refuses an `Agent` call made inside a subagent; `no-attribution.py`, which refuses a `(<person>, <date>)` tag in a rule file; `confidence-gate.py`, which sends a reply with no confidence line back at the end of a turn; `find-added-long-comments.py`, a by-hand report of the long comment blocks a branch added | `wire.sh` adds `comment-length.py`, `no-counting.py`, `no-attribution.py`, `board-gate.py`, `no-nested-agents.py`, `dod-gate.py` and `confidence-gate.py` to the workspace's `.claude/settings.json`; it does not add `git-guard.py` |
| `skills/planning-work/` | Splitting a scope into work blocks, items and one build order, plus the `business-specs` job: `SKILL.md` (the pipeline and the laws) and one `references/` file per job | the whole directory is symlinked into `.claude/skills/` |
| `skills/verify-a-claim/` | Proving or refuting a claim somebody handed you, and hunting for what a change broke around it | the whole directory is symlinked into `.claude/skills/` |
| `agents/` | The crew roles `leader`, `architect`, `researcher`, `developer` and `tester`, as Claude Code agent definitions; run one as a session with `claude --agent <role>` | the whole directory is symlinked as `.claude/agents/` |
| `docs/work-size.md` | The size class of a unit of work, `S`, `M` or `L`, by the shape of the change | symlinked into `docs/agents/` |
| `docs/definition-of-done.md` | The stop point of every unit of work an agent hands over, read by `hooks/dod-gate.py` | symlinked into `docs/agents/` |
| `docs/confidence.md` | The confidence score every reply carries: the bands by the check behind a claim, the bands for a change, where the line goes, what a low score triggers, and the track record that `scripts/self-improve/mine.py confidence` prints | symlinked into `docs/agents/` |
| `docs/crew.md` | The crew protocol every role follows: the state files, the claim board, messages, permissions, pause and handover | symlinked into `docs/agents/` |
| `skills/mode-pick/` | Picking how work runs — one session alone, one leader with subagents, peer sessions a person starts, peer sessions a leader starts — and running each, with `scripts/peerctl.py` to start, drive, measure and stop peer sessions and `scripts/land.sh` to land a crew's change | the whole directory is symlinked into `.claude/skills/` |
| `skills/board/` | The work board: `.workspace/board/` with one folder per topic, block and item, the status in each item's frontmatter, and `scripts/board.py` to add, move, land, view, check and dump the items | the whole directory is symlinked into `.claude/skills/` |
| `skills/peer-spawn/` | Starting one peer session from this session and driving it to a result with `skills/mode-pick/scripts/peerctl.py` | the whole directory is symlinked into `.claude/skills/` |
| `skills/tauri-builds/` | Building a Rust or Tauri app without filling the disk: where a build runs, what evidence keeps, the cleanup after an item, and `assets/cargo-config.toml`, the dev profile with small debug info | the directory is symlinked into `.claude/skills/`, and `assets/cargo-config.toml` is linked as the workspace's `.cargo/config.toml` |
| `skills/park/` | Parking a topic — the prompt that carries it into a fresh session | the whole directory is symlinked into `.claude/skills/` |
| `skills/remove-project/` | Removing a project with every trace it left: folder, docs, board topic, worktrees, parked prompt, installed app, jobs and memory notes | the whole directory is symlinked into `.claude/skills/` |
| `skills/writing/references/` | The review persona, the checklist, the plainness recipe | symlinked into `.claude/skills/writing/references/` |
| `skills/manual-test/` | Every testing rule: `SKILL.md` (the gate and the routing), `references/workflow.md` (the three-phase runbook), `references/browser.md` plus `scripts/` (driving a real browser without taking the user's screen) | `references/` and `scripts/` are symlinked into `.claude/skills/manual-test/`; the workspace owns its `SKILL.md`, or symlinks the shared one when it has no deltas |
| `skills/create-interactive-page/` | Building a plan, findings or write-up as an interactive HTML page, published as an Artifact so a link can be shared: the page shape, side-by-side before/after diagrams, the SVG mechanics that fail silently, and `scripts/audit-artifact.mjs` — the headless render check | the whole directory is symlinked into `.claude/skills/` |
| `docs/doc-rules.md`, `docs/pr-workflow.md` | The doc and PR runbooks | the workspace's `docs/agents/<name>.md` reads it first, then adds its own deltas — or symlinks it when there are none |
| `docs/llm-confidence-reference.md`, `docs/mermaid-diagrams.md`, `docs/plain-english-example.md`, `docs/tauri-startup-time.md`, `docs/claude-code/` | Notes with nothing workspace-specific in them | symlinked into `docs/agents/` |
| `wire.sh` | Creates every symlink above for one workspace | `agents/wire.sh <workspace>` |

## What never comes here

- `.claude/settings.json` and `settings.local.json` — permissions and hooks stay per workspace.
- A workspace's `CLAUDE.md`, its `docs/agents/README.md`, and the `SKILL.md` of the `writing` skill — those are routers into workspace paths. A workspace that adds testing rules of its own writes its own `manual-test/SKILL.md` too, reading the shared one as its base.
- A skill only one workspace uses: `pr-review` and `confluence-write` stay in `alteos`.

## Adding a workspace

```sh
agents/wire.sh <workspace-dir>
```

`wire.sh` adds the `SessionStart` hook, the comment-cap, counting and Definition of Done hooks, and the `../agents` read permission to that workspace's `.claude/settings.json`. Then give it `docs/agents/{doc-rules,pr-workflow}.md` that read the base first and hold only its own deltas. `wire.sh` symlinks the shared `manual-test/SKILL.md` for you; replace it with a real file — reading the shared one as its base — only once the workspace has testing rules of its own.

## Adding or changing a rule

The test is in `rules.md`, section "Where a new rule goes": a rule that names no single workspace's repo, service, tracker, env or stack belongs here, and nowhere else. A rule that names one belongs in that workspace. Never both.
