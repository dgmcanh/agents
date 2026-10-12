---
name: mode-pick
description: 'Pick how a piece of work runs — one session alone, one leader with subagents, peer sessions a person starts, or peer sessions a leader starts and replaces — and run that mode: who may start sessions, each member''s model and effort, reading a peer''s context window, replacing a peer from a handover, renewing a leader. Load it once the work is sized per `docs/agents/work-size.md` and the size is M or L, before work that more than one session or subagent will share, before any `claude` process is started from a shell, and when the user says "size this work", "which mode", "which way should we run this", "one session or a crew", "auto spawn sessions", "promote this session to leader", "renew the leader", "the peer is out of context", or "pick the model and effort". An S job runs Independent without loading it. Not for starting and driving one peer — the `peer-spawn` skill owns that.'
---

# Work modes

The ways a piece of work runs, how to pick one, and how to run each. Every crew mode follows `docs/agents/crew.md`, and every unit handed over meets `docs/agents/definition-of-done.md`.

## The modes

| Mode | Who starts sessions | Who coordinates |
| --- | --- | --- |
| **Independent** | the person: one session, no `--agent` role (`claude -n <name>`) | that session |
| **One-session crew** | the person: one `claude --agent leader` | the leader, through subagents it spawns with the Agent tool |
| **Peer manual** | the person: every session, `claude --agent <role> -n <name>`, one promoted to leader | the leader, through `SendMessage` and files |
| **Peer auto** | the person starts the leader; the leader starts and stops the peers with `scripts/peerctl.py` | the leader |

In a crew, only the leader starts a peer or spawns a subagent.

## Picking a mode

Size first, per `docs/agents/work-size.md`, from the ask and a first read of the code it touches. Name the size and the mode in the first line of your reply, with the board item id, and in the item's log line (`board.py mv … --note`) or brief. No plan is written for the pick.

| Size | Mode |
| --- | --- |
| **S** | Independent, with the subagent review the `rules.md` sizing rule names; it reports to a file and you fix what it finds. |
| **M** | Independent build, then one fresh `tester` subagent re-runs the cases and the neighbours on a fresh build and reports to a file; you fix and re-run what it finds. A second fresh subagent reviews the diff before the PR. A design note only on a module boundary, a write path or a secret path. |
| **L** | One-session crew: one design note per block, a developer and a tester per item, the structural review beside the test, one review of the block's diff at the end by a peer session that built none of it, one final pass per block. Peer auto when the blocks share no files. |

- **Peer auto over a one-session crew** when the blocks share no files and each gets its own `git worktree` and build target, or when a member must outlive one item. It needs the `peerctl` allow rule the `peer-spawn` skill names; without it, run a one-session crew and name the rule. Peer manual only on the person's word.
- **Re-size when the work grows**: a second module, an interface, a stored format, or a write, secret or boundary path moves the item up a size; stop where the tree builds, write the new size, switch mode with the work so far named in the brief.
- **The person's word beats this table**, and a workspace may set its own default.

## Keeping a crew fast

- **Per item**: build; test and structural review at the same time; one fix pass; a re-run of the failed cases and the areas the fix touched. No re-review per fix: the architect reads the fix diffs in the block review.
- **A brief** follows the subagent rules of `../agents/rules.md`, and adds: the item text, its own worktree, port, browser session and data prefix, the Definition of Done section of its unit, `docs/agents/crew.md` only when the member shares a live tree, and "write your results to a file and reply with a short summary and its path". Spawn every subagent without a `name`: a named subagent never returns its report.
- **A design note and a report are a screenful each**: the result line, the files, the test names, each failure with its line, the decisions, the items not met. Evidence goes in files beside it.
- **Every mode keeps its items on the workspace board (the `board` skill). A one-session crew keeps no `now` files; a peer crew, manual or auto, keeps every file of the `docs/agents/crew.md` table.** The tester of an item is never its builder. Each developer takes its own worktree and build target; the tree the stack serves changes only by a land (`docs/agents/crew.md`).
- **One machine, one budget.** A full suite runs with `--maxWorkers=2` while the crew runs, a developer iterating runs only the test files it touched, and recordings and full suites take turns. The plain gate runs once at the freeze, with every recorder and browser paused for it, never held for a quiet machine.
- **A tool the crew builds for itself is an item.** It is sized, noted, tested by a member that did not build it, and its owner stays until the last result that rests on it is in.
- **The freeze ends the crew.** The final pass starts at the freeze; every member with an empty queue writes its catches file and stops; the tail (the final pass, the run document, the pull requests) is one prover plus the leader.

## Model and effort per member

| Work | Model | Effort |
| --- | --- | --- |
| A lookup, a file read, a mechanical runner pass, a re-run of cases that exist | Haiku | `low` |
| A bounded build or fix of size S, a test pass of one area, a doc edit | Sonnet | `medium` |
| A design note, a build of size M or larger, a review, a write or secret path, a module boundary, a final pass | Opus | `high` |

A member moves up a row when its first result comes back wrong. A peer takes `--model` and `--effort`. A subagent takes its role card's (`leader`, `architect`, `researcher`, `developer` at Opus `high`, `tester` at Sonnet `medium`); the Agent call's `model` overrides the model only. A tester's final pass runs with `model: "opus"`. The leader logs each pick and its reason.

## The peer modes

- **Peer manual**: the person starts each session from the workspace root and pastes its brief, and promotes one to leader by starting it with `--agent leader` or by telling a running session so and handing it the crew files. The crew protocol runs in full.
- **Peer auto**: the leader starts, drives, measures and stops each peer with `peerctl.py` the way the `peer-spawn` skill says; [references/peer-auto.md](references/peer-auto.md) adds closing a peer, starting a fresh one from its handover, and refreshing a session on "refresh yourself" or at 60% context: the old one parks and starts its successor, the successor closes the old one. Never approve a peer's permission prompt: that approves for the person. The person owns the renewal limit and the allow rule.

## Scripts

- **`scripts/land.sh`** — the leader lands each item from a developer's worktree onto the tree the stack serves with it, the way `docs/agents/crew.md` says: it commits only the named paths, refuses a test file that loses lines, aborts on a conflict, marks the ids `testing` on the board and resets a clean developer tree. Usage: `IDS="item ids" "$HOME"/workspace/agents/skills/mode-pick/scripts/land.sh <dev tree> <served tree> <board root> "<message>" <path>...`; the header names the optional `ALLOW_TEST_LOSS` and `RESTART_MATCH`.
- **`scripts/peerctl.py`** — starts, drives and stops a peer; the `peer-spawn` skill owns its use.
- **Self-tests**, after any change to a script: `sh "$HOME"/workspace/agents/skills/mode-pick/scripts/test_land.sh` and `sh "$HOME"/workspace/agents/skills/mode-pick/scripts/test_peerctl.sh`. Each prints `ok` or `FAIL` lines and exits 1 on any failure.
