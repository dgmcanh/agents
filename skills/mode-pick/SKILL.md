---
name: mode-pick
description: Pick how a piece of work runs — one session alone, one leader with subagents, peer sessions a person starts, or peer sessions a leader starts and replaces — and run that mode: who may start sessions, which model and effort each member gets, how to read a peer's context window, how to close a peer and start a fresh one from a handover, and how a leader renews itself. Load it at the start of every piece of work, after sizing it per `docs/agents/work-size.md`, before work that more than one session or subagent will share, when the user says "size this work", "which mode", "which way should we run this", "one session or a crew", "auto spawn sessions", "promote this session to leader", "renew the leader", "the peer is out of context", or "pick the model and effort", and before any `claude` process is started from a shell. The crew protocol itself (state files, claim board, messages, permissions) stays in `docs/agents/crew.md`.
---

# Work modes

The ways a piece of work runs, how to pick one, and how to run each. Every crew mode also follows the crew protocol, `docs/agents/crew.md` (shared copy `../agents/docs/crew.md`), and every handed-over unit meets `docs/agents/definition-of-done.md`.

## The modes

| Mode | Who starts sessions | Who coordinates |
| --- | --- | --- |
| **Independent** | the person starts one session with no `--agent` role (`claude -n <name>`) | that session, with Claude Code's default behavior under the workspace's rules |
| **One-session crew** | the person starts one leader (`claude --agent leader`) | the leader, through subagents it spawns with the Agent tool |
| **Peer manual** | the person starts every session (`claude --agent <role> -n <name>`) and promotes one to leader | the leader, through `SendMessage` and files |
| **Peer auto** | the person starts the leader; the leader starts and stops the peers with `scripts/peerctl.py` | the leader |

**In a crew, only the leader starts a peer or spawns a subagent.** The crew protocol owns that rule.

## Picking a mode

The size of the work picks the mode. Size the work first, per `docs/agents/work-size.md`, from the ask and a first read of the code it touches, and name the size and the mode in the first line of your reply and in the item's row or brief. No plan is written for the pick.

| Size | Mode |
| --- | --- |
| **S** | Independent. Before it ships, a final pass of its cases runs on a fresh build. |
| **M** | One-session crew: a developer and a tester, never the same agent; an architect only where the change crosses a boundary. |
| **L** | One-session crew with an architect's design note before the build and its review after; peer auto when the work splits into blocks that share no files. |

- **One-session crew or peer auto, within M and L**: one-session crew when the items in hand touch one tree, or when the work is one item whose design, build and test follow each other. Peer auto when the backlog holds blocks that share no files and each gets its own `git worktree` and build target, or when a member must outlive one item, such as a tester holding the one window across lanes. Peer auto needs the `peerctl` allow rule in the workspace's `settings.local.json`; without it, run a one-session crew and tell the person what the rule would be.
- **Peer auto is the default of the peer modes.** Peer manual only on the person's word: when they want to watch or steer a peer in a terminal of their own, or a block needs a tool or a permission an off-screen peer cannot be given. A peer that reaches a permission prompt stops there with nobody to answer.
- **Re-size when the work grows.** An edit that reaches a second module, an interface, a stored format, or a write, secret or boundary path moves the item up a size: stop at a point where the tree builds, write the new size, and switch to that size's mode with the work so far named in the brief.
- **The person's word beats this table**, and a workspace may set its own default.

## Model and effort per member

The leader picks the model and the effort of each member from the work, and writes the pick and its reason in its log. Size is the class of `docs/agents/work-size.md`.

| Work | Model | Effort |
| --- | --- | --- |
| A lookup, a file read, a mechanical runner pass, a re-run of cases that exist | Haiku | `low` |
| A bounded build or fix of size S, a test pass of one area, a doc edit | Sonnet | `medium` |
| A design note, a build of size M or larger, a review, a write path, a secret path, a module boundary, a final pass | Opus | `high` |

A member moves up a row when its first result comes back wrong. A peer takes `--model` and `--effort`. A subagent takes the model and effort of its role card (`agents/<role>.md`: `leader`, `architect`, `researcher` and `developer` at Opus `high`, `tester` at Sonnet `medium`); the Agent call's `model` overrides the card's model, and nothing overrides its effort per call. A tester's final pass is spawned with `model: "opus"`.

## One-session crew

- **Spawn every subagent without a `name`.** A named subagent never returns its report.
- **Every brief names** `../agents/rules.md` (a subagent gets no `SessionStart` hook), `docs/agents/crew.md`, `docs/agents/definition-of-done.md`, the item, the spec sections, the case ids and the files in play, and "write your results to a file and reply in one line naming it". In a crew this bends the `../agents/rules.md` rule that a subagent's report is the only thing that comes back and nobody sees the files it wrote: the file is the report, and the leader reads it. It names nothing the item does not need.
- **The tester of an item is never its builder.** An architect writes a design note before an item above size S and before a change to a write path, a secret path or a module boundary, and reviews the diff after.
- **One developer edits a tree at a time**, or each takes its own `git worktree` and build target.

## Peer manual

- **The person starts each session** from the workspace root with `claude --agent <role> -n <name>` and pastes its brief.
- **Promoting a session to leader**: the person starts it with `claude --agent leader -n <name>`, or tells a running session it is the leader and hands it the crew files. From then on that session alone briefs, decides and parks the crew.
- **The crew protocol runs in full**: the crew `README.md`, a `now` file per member, the claim board, messages that carry a handoff and not state.

## Peer auto

The leader starts, drives, measures and stops each peer with `scripts/peerctl.py`, the way the `peer-spawn` skill says; load it before the first `peerctl start`. [references/peer-auto.md](references/peer-auto.md) holds what a crew adds: closing a peer and starting a fresh one, and renewing the leader.

- **Never approve a peer's permission prompt.** That approves for the person. The reference says how to deny it.
- **The person owns the renewal limit and the allow rule** that lets a leader start a peer that may itself run `peerctl`.
