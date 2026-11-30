# agents

The shared Claude Code setup for every workspace under `~/workspace`. A rule, a skill or a runbook that does not name one workspace lives here once, and each workspace links to it.

`alteos/` and `self/` are wired today.

## What is in here

| Path | Holds | How a workspace gets it |
| --- | --- | --- |
| `rules.md` | The standing rules both workspaces apply every session, plus where a new rule goes | the line `@../agents/rules.md` in the workspace `CLAUDE.md`, an import from outside the project that Claude Code loads once the person allows it in the dialog at the first session start; it then loads in every session and every subagent |
| `hooks/` | `comment-length.py`, the comment cap on every code write; `no-counting.py`, the counting rule on markdown, code comments and outbound text; each of those states its rule once per session. `dod-gate.py`, which lists the Definition of Done items at a first push and a PR create, ready or body edit, and checks a done claim after a code edit; `board-gate.py`, the board item every edit on a ticket branch needs; `git-guard.py`, the git rules; `cargo-target.py`, which refuses a `CARGO_TARGET_DIR` naming another checkout's `target/`; `find-added-long-comments.py`, a by-hand report of the long comment blocks a branch added | `wire.py` adds `comment-length.py`, `no-counting.py`, `board-gate.py`, `cargo-target.py` and `dod-gate.py` to the workspace's `.claude/settings.json`, each wrapped so a missing script exits 0, denies `Agent(fork)`, `Agent(Explore)` and `Agent(Plan)` and sets `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1`, `CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES=1` and `CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR=1`; it does not add `git-guard.py` |
| `skills/planning-work/` | Splitting a scope into work blocks, items and one build order, plus the `business-specs` job: `SKILL.md` (the pipeline and the laws) and one `references/` file per job | the whole directory is symlinked into `.claude/skills/` |
| `skills/claim-verify/` | Proving or refuting a claim somebody handed you, and hunting for what a change broke around it | the whole directory is symlinked into `.claude/skills/` |
| `skills/bug-hunt/` | Hunting bugs in one repo, service or app on this machine: `SKILL.md` (the phases, the gate, the verdicts), `references/lenses.md` (the questions every entry point gets, and the shapes that are not a bug), `references/records.md` (the files of a hunt and their columns), `scripts/hunt_ledger.py` (the file manifest and the check that nothing was left out) | the whole directory is symlinked into `.claude/skills/` |
| `agents/` | The subagent roles `researcher`, `tester` and `reviewer`, as Claude Code agent definitions, each with its model and effort, the reviewer with read-only tools | the whole directory is symlinked as `.claude/agents/` |
| `docs/work-size.md` | The size class of a unit of work, `S`, `M` or `L`, by the shape of the change | symlinked into `.claude/docs/` |
| `docs/subagent-reference.md` | The evidence behind the subagent rule in `rules.md`: our measured runs and usage, and what vendors and studies say | symlinked into `.claude/docs/` |
| `docs/ui-check-reference.md` | The evidence behind the `ui-check` skill: what our sessions measured about UI builds that reached the user with the look wrong, what studies measured about a model reviewing a screenshot, and the sources behind each threshold of its checklist | symlinked into `.claude/docs/` |
| `docs/test-case-reference.md` | The evidence behind the `test-design` skill: what the testing literature, the test design syllabi and the studies of agent-written tests say, and what our suites show | symlinked into `.claude/docs/` |
| `docs/board-reference.md` | The evidence behind the `board` skill: what other trackers and vendor guidance do, and what our runs on the board measured | symlinked into `.claude/docs/` |
| `docs/board/` | The design of the work board on SQLite, the plan that built it, its decision log and its known issues | symlinked into `.claude/docs/` |
| `docs/harness-lesson.md` | The pass every session runs itself on a lesson about how agents work: what counts as a lesson, the ruling and gate checks before any harness change, and what makes the change valid | read at its path, `../agents/docs/harness-lesson.md`, from the standing rule in `rules.md` and from the `grind` skill |
| `docs/definition-of-done.md` | The stop point of every unit of work an agent hands over, read by `hooks/dod-gate.py` | symlinked into `.claude/docs/` |
| `docs/confidence.md` | The confidence score on a claim: the bands by the check behind it, the bands for a change, and the bar a claim meets before it goes into a doc or leaves the machine | symlinked into `.claude/docs/` |
| `skills/board/` | The work board: `.workspace/board/board.db` holding every topic, block, item and log line, the folders holding only run files, `scripts/board.py` to add, move, land, view, check and dump the items and to land the items whose pull requests merged, and `assets/board.html`, the template of the kanban a person opens offline | the whole directory is symlinked into `.claude/skills/` |
| `skills/tauri-builds/` | Building a Rust or Tauri app without filling the disk: where a build runs, what evidence keeps, the cleanup after an item, and `assets/cargo-config.toml`, the dev profile with small debug info | the directory is symlinked into `.claude/skills/`, and `assets/cargo-config.toml` is linked as the workspace's `.cargo/config.toml` |
| `skills/grind/` | Working a long scope — the whole board, a topic, or named items — to the end without the user: the queue, the per-item loop, the forks it rules alone, a lite harness-learn on each lesson, and the one report at the end | the whole directory is symlinked into `.claude/skills/` |
| `skills/park/` | Parking a topic — the short card at the workspace root, plus the handover on the board where the board cannot hold the state | the whole directory is symlinked into `.claude/skills/` |
| `skills/peers/` | Peer sessions: `scripts/peerctl.py` to start, drive, watch and stop a peer and to list every live session of every Claude account with the address `SendMessage` takes, and `vscode-peer-tabs/` for a VS Code terminal tab per peer | the whole directory is symlinked into `.claude/skills/` |
| `skills/peer-build/` | Handing a planned change to a peer session on another model and watching it: when the split pays, what the brief holds, the timed looks, when the watcher types into the peer, and the watch list it checks before it reports | the whole directory is symlinked into `.claude/skills/` |
| `skills/remove-project/` | Removing a project with every trace it left: folder, docs, board topic, worktrees, park card, installed app, jobs and memory notes | the whole directory is symlinked into `.claude/skills/` |
| `skills/workspace-cleanup/` | Freeing disk in a workspace: the board prune and compact, the uv cache prune, then the merged worktrees, build trees and Docker by their own skills | the whole directory is symlinked into `.claude/skills/` |
| `skills/backup/` | Backing up `~/workspace` and every `~/.claude*` entry to an encrypted disk image on an external drive: `SKILL.md` (the run, the failures, the restore), `scripts/backup.py` (the listing, the archive, the read-back), `scripts/test_backup.py` and `references/macos-disk-image.md` (how the disk image commands behave with no terminal). Runs only by `/backup` | the whole directory is symlinked into `.claude/skills/` |
| `skills/mac-uninstall/` | Removing a Mac app or installer-script install with every leftover it wrote, and what only the user can remove | the whole directory is symlinked in |
| `skills/writing/references/` | The review persona, the checklist, the plainness recipe, and `rules-for-agents.md`, how a rule file is written | symlinked into `.claude/skills/writing/references/` |
| `skills/manual-test/` | Every testing rule: `SKILL.md` (the gate and the routing), `references/workflow.md` (the three-phase runbook), `references/browser.md` plus `scripts/` (driving a real browser without taking the user's screen) | `references/` and `scripts/` are symlinked into `.claude/skills/manual-test/`; the workspace owns its `SKILL.md`, or symlinks the shared one when it has no deltas |
| `skills/ui-check/` | Proving the look and the motion of a rendered UI before a person sees it: `SKILL.md` (the composition rule, the pass, the matrix, the ruling read-back, the tiered checklist), `scripts/cell.mjs` (one cell of the matrix over CDP: viewport, scheme, pointer, the probe at rest and open, the diff, the screenshots), `scripts/look.js` (the geometry probe), `scripts/frames.mjs` and `frames.py` (a transition captured over CDP and read as a motion curve), `scripts/test_look.sh` and `test_frames.py` with their fixtures | the whole directory is symlinked into `.claude/skills/` |
| `skills/test-design/` | Designing the test cases of a change at any layer: `SKILL.md` (what a case is, where the cases come from, the expected values, the cases never written, a bug fix, the check on the list) and `references/edge-cases.md` (the technique per shape of rule, and the error list) | the whole directory is symlinked into `.claude/skills/` |
| `skills/artifact-write/` | Writing a plan, findings or write-up as an HTML page, kept local and published as an Artifact only when the user asks for a link: the page shape, side-by-side before/after diagrams, the SVG mechanics that fail silently, and `scripts/audit-artifact.mjs` — the headless render check | the whole directory is symlinked into `.claude/skills/` |
| `skills/repos-sync/`, `skills/harness-learn/`, `skills/harness-sync/`, `skills/harness-change/`, `skills/intake/` | Syncing every checkout and the open pull requests; learning from the transcripts and auditing the setup; bringing the wired workspaces' setups in step; making one harness change the user asks for, or naming the part that already covers it; filing what the user shows as board items. All but `repos-sync` run only by `/name` | each directory is symlinked into `.claude/skills/` |
| `docs/doc-rules.md`, `docs/pr-workflow.md` | The doc and PR runbooks | the workspace's `.claude/docs/<name>.md` reads it first, then adds its own deltas — or symlinks it when there are none |
| `docs/llm-confidence-reference.md`, `docs/plain-english-example.md`, `docs/opus-5-5-effort-medium-vs-high-2026-10-24.md`, `docs/claude-code/` | Notes with nothing workspace-specific in them | symlinked into `.claude/docs/` |
| `.python-version` | The Python version every agent Python run uses, `3.14`, uv-managed | `wire.py` installs it with `uv python install`, links `<workspace>/.python-version` to it, and writes each hook command as `python<version>` |
| `ruff.toml` | The ruff format and lint settings for Python files: line length 120, lint rules `E9` and `F` | `wire.py` links `<workspace>/ruff.toml` to it |
| `scripts/claude-account/` | The account launcher: picks the Claude account per start, skips one disabled until a time, and links what every account shares into `~/.claude` (`docs/claude-code/multi-account.md`), with its test | `~/.local/bin/claude-account` links to it; `CLAUDE_LAUNCHER` names that link |
| `scripts/tree-hash.sh` | The id of a repository's working tree, tracked and untracked files and each submodule's, through a temporary index; a tester compares it with the one beside the builder's gate log | called by its path, `"$HOME"/workspace/agents/scripts/tree-hash.sh <repo>` |
| `wire.py` | Creates every symlink above for one workspace | `uv run agents/wire.py <workspace>` |

## What never comes here

- `.claude/settings.json` and `settings.local.json` — permissions and hooks stay per workspace.
- A workspace's `CLAUDE.md`, its `.claude/docs/README.md`, and the `SKILL.md` of the `writing` skill — those are routers into workspace paths. A workspace that adds testing rules of its own writes its own `manual-test/SKILL.md` too, reading the shared one as its base.
- A skill only one workspace uses: `pr-review` and `confluence-write` stay in `alteos`.

## Adding a workspace

```sh
uv run agents/wire.py <workspace-dir>
```

`wire.py` adds the shared hooks and the `../agents` read permission to that workspace's `.claude/settings.json`, and warns when its `CLAUDE.md` lacks the line `@../agents/rules.md`; at the next session start, choose "Yes, allow external imports", the dialog's second option. Then give it `.claude/docs/{doc-rules,pr-workflow}.md` that read the base first and hold only its own deltas. `wire.py` symlinks the shared `manual-test/SKILL.md` for you; replace it with a real file — reading the shared one as its base — only once the workspace has testing rules of its own.

## Adding or changing a rule

The test is in `rules.md`, section "Where a new rule goes": a rule that names no single workspace's repo, service, tracker, env or stack belongs here, and nowhere else. A rule that names one belongs in that workspace. Never both.
