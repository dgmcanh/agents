---
type: Technical Spec
---
# The shared parts

This page lists the parts more than one workspace turns on: each part's topic, the scopes it is on in, the parts it needs and its entries by group.

The rules that place a piece in a part, and the groups, are in [1-layout.md](1-layout.md). `handbook show <part>` prints a part's entries in full.

## The parts

One block per part, in name order. A group a part brings nothing in is left out.

### `auto-mode`

The auto mode defaults, and the allow and soft-deny rules on stopping processes.

- **Topic**: auto mode
- **On in**: `self`, `alteos`
- **Enforcement**: auto mode allow: `$defaults`; auto mode allow: `kill` of exact PIDs verified as the agent's own; auto mode soft deny: `$defaults`; auto mode soft deny: `kill` by name or pattern

### `board`

The work board on qboard: its rule, the gate on edits in a ticket's tree and on shell writes under a source tree, and the intake of reported issues.

- **Topic**: the work board
- **On in**: `self`, `alteos`
- **Needs**: `python-uv`, `core`
- **Instructions**: `rules/board.md`
- **Knowledge**: skill `intake`; `docs/board-reference.md`; `docs/board`; the `qboard` skill comes from `qboard skill install`
- **Enforcement**: hook on `PreToolUse`: `Edit|MultiEdit|Write` runs `qboard gate`, a gate; hook on `PreToolUse`: `Bash hooks/shell-gate.py`, a gate
- **State**: `.workspace/board/items/`, `board.toml` and the run files under `.workspace/board/artifacts/`, all written by `qboard`

### `comments`

Code comments capped at two lines of prose, refused before the write.

- **Topic**: code comments
- **On in**: `self`, `alteos`
- **Needs**: `core`
- **Instructions**: `rules/comments.md`
- **Enforcement**: hook on `PreToolUse`: `Edit|MultiEdit|Write|Read hooks/comment-length.py`, a gate; hook on `PostToolUse`: `Bash hooks/comment-length.py`

### `core`

The rules that name no other part, the hooks' shared helper and the temp-folder pick guard.

- **Topic**: the rules every workspace shares
- **On in**: `self`, `alteos`
- **Instructions**: `rules/core.md`
- **Knowledge**: `docs/claude-code/bash-tool-runs-zsh.md`
- **Enforcement**: hook on `PreToolUse`: `Bash hooks/tmp-rm.py`, a gate; additionalDirectories `../agents`
- **In no group**: env `CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR=1`; setting `skillListingBudgetFraction`

### `done-gate`

The Definition of Done and the work size, enforced at a push, a pull request, a review spawn, a status cell and a done claim.

- **Topic**: the Definition of Done
- **On in**: `self`, `alteos`
- **Needs**: `core`, `testing`, `board`
- **Instructions**: `rules/done-gate.md`
- **Knowledge**: `docs/definition-of-done.md`; `docs/work-size.md`; `docs/confidence.md`; `docs/llm-confidence-reference.md`
- **Enforcement**: hook on `PreToolUse`: `Agent hooks/dod-gate.py`, a gate; hook on `PreToolUse`: `Bash hooks/dod-gate.py`, a gate; hook on `PreToolUse`: `Edit|MultiEdit|Write|Read hooks/dod-gate.py`, a gate; hook on `Stop`: `hooks/dod-gate.py`, a gate

### `harness`

Changing, syncing and learning the harness itself: its skills, the skill lint, the evals and the lesson pass.

- **Topic**: the harness itself
- **On in**: `self`, `alteos`
- **Needs**: `python-uv`, `writing`
- **Instructions**: `rules/harness.md`
- **Knowledge**: skill `harness-change`; skill `harness-learn`; skill `harness-sync`; `docs/harness-lesson.md`; `docs/claude-code/instruction-loading.md`; `docs/claude-code/permission-prompt.md`; `docs/claude-code/rule-adherence-reference.md`; `docs/claude-code/test-a-rule-live.md`; `docs/claude-code/test-a-stop-hook-live.md`
- **Enforcement**: hook on `PreToolUse`: `Edit|MultiEdit|Write|Read hooks/skill-lint.py`, a gate; hook on `PostToolUse`: `Bash hooks/skill-lint.py`; hook on `PreToolUse`: `Edit|MultiEdit|Write hooks/lookup-gate.py`, a gate

### `housekeeping`

Freeing disk and removing what work left: workspace cleanup, project and Mac app removal, backups.

- **Topic**: cleanup and removal
- **On in**: `self`, `alteos`
- **Needs**: `board`, `repos-sync`
- **Knowledge**: skill `workspace-cleanup`; skill `remove-project`; skill `mac-uninstall`; skill `backup`

### `peers`

Peer sessions: start, drive and watch them, hand them a build, grind a scope, park and unpark a topic.

- **Topic**: peer sessions
- **On in**: `self`, `alteos`
- **Needs**: `python-uv`, `board`
- **Instructions**: `rules/peers.md`
- **Knowledge**: skill `peers`; skill `peer-build`; skill `grind`; skill `park`; `docs/claude-code/peer-sessions.md`
- **Enforcement**: allow `Bash(uv run .claude/parts/peers/skills/peers/scripts/peerctl.py:*)`; auto mode allow: `rm` of a park card once its topic has no open item; auto mode allow: `peerctl.py stop` of a peer this session started or the user named, in the Alteos workspace

### `pr-workflow`

How many pull requests, what happens before one opens, its description, and that a person merges.

- **Topic**: pull requests
- **On in**: `self`, `alteos`
- **Instructions**: `rules/pr-workflow.md`
- **Knowledge**: `docs/pr-workflow.md`; `docs/claude-code/ship-and-steward.md`

### `react-tailwind`

React, Tailwind and TypeScript rules: no class constants, date-fns for date math.

- **Topic**: React and Tailwind
- **On in**: `self`, `alteos`
- **Needs**: `core`
- **Instructions**: `rules/react-tailwind.md`
- **Enforcement**: hook on `PreToolUse`: `Edit|MultiEdit|Write|Read hooks/tailwind-classes.py`, a gate; hook on `PostToolUse`: `Bash hooks/tailwind-classes.py`

### `repos-sync`

Sync every source checkout, bring open pull requests up to their base, prune merged branches.

- **Topic**: the source checkouts
- **On in**: `self`, `alteos`
- **Needs**: `python-uv`
- **Knowledge**: skill `repos-sync`

### `subagents`

The researcher, tester and reviewer role cards, the agent types denied, and no nested spawns.

- **Topic**: subagents
- **On in**: `self`, `alteos`
- **Instructions**: `rules/subagents.md`
- **Knowledge**: `docs/subagent-reference.md`; `docs/opus-5-5-effort-medium-vs-high-2026-10-24.md`
- **Delegation**: role card `researcher`; role card `reviewer`; role card `tester`
- **Enforcement**: deny `Agent(fork)`; deny `Agent(Explore)`; deny `Agent(Plan)`
- **In no group**: env `CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES=1`; env `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1`

### `testing`

Proving a change works: test design, the manual test run every change passes before hand-back, the usability and look pass of a rendered UI with the UI rules stated on a session's first UI-file edit, the live polish session, a handed claim proved or refuted, and the bug hunt with its coverage ledger.

- **Topic**: proving a change works
- **On in**: `self`, `alteos`
- **Needs**: `core`, `board`
- **Instructions**: `rules/testing.md`
- **Knowledge**: skill `test-design`; skill `manual-test`; skill `ui-check`; skill `polish`; skill `claim-verify`; skill `bug-hunt`; `docs/test-case-reference.md`; `docs/ui-check-reference.md`
- **Enforcement**: hook on `PreToolUse`: `Edit|MultiEdit|Write|Read hooks/ui-rules.py`; hook on `PostToolUse`: `Bash hooks/ui-rules.py`

### `writing`

How a text a person reads is built: the writing skill's references, the doc rules and the no-counting guard; the planning docs, with no estimates or phases; and HTML pages for a reader in the house style, kept local or published as an Artifact.

- **Topic**: writing
- **On in**: `self`, `alteos`
- **Needs**: `core`
- **Instructions**: `rules/writing.md`; `rules/artifact.md`
- **Knowledge**: skill `writing`; skill `planning-work`; skill `artifact-write`; `docs/doc-rules.md`; `docs/plain-english-example.md`
- **Enforcement**: hook on `PreToolUse`: `Edit|MultiEdit|Write|Read hooks/no-counting.py`, a gate; hook on `PreToolUse`: `Bash hooks/no-counting.py`, a gate; hook on `PreToolUse`: `mcp__claude_ai_Slack__.* hooks/no-counting.py`, a gate; hook on `PostToolUse`: `Bash hooks/no-counting.py`
