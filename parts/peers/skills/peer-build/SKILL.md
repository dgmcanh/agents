---
name: peer-build
description: >-
  Hand a planned change to a peer session on Opus to build, and watch it: the brief, the timed looks,
  when to type into the peer, and the watch list checked before done. Load it on "spawn a peer to do the work,
  you watch", "let opus build it", "hand the build to a peer", "plan here, build in a peer". Not for peerctl
  commands (`peers`), a review peer, or a subagent pass.
argument-hint: "<board item id>"
---

# Peer build

One session plans a change and takes the user's rulings. A peer session on Opus builds it. The planning session watches. The watcher holds what the peer lacks, the rulings and the brief, so its checks are conformance and the honesty of the run; the bug hunt stays with the fresh tester and reviewer the peer starts. The `peers` skill owns the `peerctl` commands and their traps: load it first.

```sh
P=.claude/parts/peers/skills/peers/scripts/peerctl.py   # uv run $P, from the workspace root
```

## 1. When to split

- **Split** a change of size M or L, by the workspace's work size, whose plan is settled: every fork ruled, the board item in place.
- **Build it in this session** when it is size S, when it edits files this session is editing, or when the plan leaves nothing to decide: the handoff then costs more than the build.
- **One builder per item.** A second peer writing the same files makes conflicting choices.
- **Review a size L plan before its peer starts.** A fresh `reviewer` reads it against the rulings, the research and the code, and its findings go into the plan first, since a gap costs a whole build round once a peer builds from it.

## 2. The brief

The peer loads the rules itself and none of this session's history, so the brief is a file: `brief.md` in the board item's folder.

| Part | Holds |
| --- | --- |
| The item | The board item id, the ticket, the size, the repository, the worktree and the branch to take |
| What to build | The behaviour as constraints and testable outcomes, with `path:line` for each place the plan names |
| Rulings | Each ruling the user made, marked closed: the peer applies it and never reopens it |
| Open checks | What the plan could not confirm, for the peer to settle and log |
| Fences | The files, services and items it must not touch |
| Done | The Definition of Done section that applies, the evidence folder, each write that leaves the machine and whose prompt it is |
| The report | The file to write last, `peer-report.md` beside the brief: what landed, each place it departed from the brief with the reason, the rulings it took alone, what is unproved, what it left running |

- **Say who rules a new fork.** One the brief and the rulings do not settle is the peer's to rule inside their intent, logged on the board item, except where a new deployed unit lives, which goes back to the user by the placement ask in `.claude/parts/core/rules/core.md`.
- **Start it on Opus**: `uv run $P start <name> --model opus`, then `uv run $P type <name> "Read <brief path> and do the work it describes, end to end."`. A code change is always built on Opus, never Sonnet, whatever model the watcher runs on.

## 3. Watching

Run `uv run $P watch <name> <report path> 10` as a background Bash call and re-arm it after each return. It returns when the peer ends its turn, stops at a prompt, exits or writes the report, and after 10 minutes otherwise. The report path must not exist yet, or `watch` returns at once: a second round of work gets its own report file, named in what you type.

**At a timed return, take one look**: `uv run $P screen <name> 1500`, `git -C <worktree> status --short`, and the board item.

| The return or the look shows | Do |
| --- | --- |
| A prompt for a write that leaves the machine, or one the user's ask covers | Leave it and tell the user what it asks |
| The peer needs the user's word for a step, such as an approval or a step on the user's screen | Ask the user to type it in the peer's own window, never relay it with `type`: the peer's permission check reads a relayed word as the watcher's and refuses it |
| A prompt the brief did not plan | `uv run $P key <name> esc`, then type the form that needs no prompt. Never approve |
| The turn ended on a question | Answer from the brief and the rulings. A fork they do not settle goes to the user |
| The turn ended with work owed and no question | Type what is still owed |
| The turn ended while the peer waits on its own background work, such as a CI watch | `watch` now returns at once: wait on the file or the remote state that work will change, in a bounded background loop |
| The peer died | Read the cause in `screen` and report it |

**Typing into a running turn.** `type` during a turn queues a note the peer reads at its next step. `key <name> esc`, then `type`, stops the turn.

- **Queue a note** when this session holds something the peer lacks: a ruling that came after the brief, except an approval the peer's next step waits on, which goes by the user's-word row above, a correction to the brief, a fact that saves a search, a finding from a look.
- **Interrupt** when the peer changes a closed ruling, works outside the fences, is about to send something nobody approved, repeats one failing step, or follows a path this session knows is wrong.
- **Type nothing else.** A watcher that steers each step becomes the builder's bottleneck.

## 4. The watch list

Check each row after the report lands and before you tell the user anything is done. Read only: a miss goes back to the peer with `type`, and a ruling goes to the user. `<base>` is the commit the branch started from.

| Watch | Check | A miss |
| --- | --- | --- |
| Scope | `git diff --name-only <base>..HEAD` against the brief | A file outside the brief that the report does not explain |
| Rulings | Each closed ruling, found in the diff | One changed or reopened |
| Departures | Each departure and each ruling the peer took alone, from the report | One that changes behaviour beyond the ask: name it to the user |
| Acceptance | Each criterion against the test or evidence file that proves it, opened | A criterion with no file is unproved: run that one yourself |
| Existing tests | The diff of each test file that existed at `<base>` | An assertion removed, loosened or replaced by a mock |
| New tests bite | The red run of each new test, on the old tree or on a planted fault | A test with no red run |
| The whole diff | One read against the brief and the code path the change must match: what is missing, extra or misread | A place where the change and the brief disagree |
| The run | The peer's window and the board log: the commands it claims, the prompts it hit | "Done" claimed with a step of the brief not run |
| Independent checks | The log line naming the second prover and the reviewer | A check the builder ran on its own work |
| Outward | Each push, pull request, ticket write and message against what the user approved | Something sent unasked, or a local path in it |
| The report | Each figure in it, traced to a file | A claim with no command output behind it |
| Leftovers | Processes, shared-environment claims, worktrees, test data | Anything running or held that the report does not name |

## 5. Report and close

- **Report once**: what landed, the rulings the peer took alone, each watch-list miss and what became of it, what is unproved.
- **The peer owns the item's status**; watching takes no board item.
- **Stop the peer** with `uv run $P stop <name>` when it owes nothing more, not while a step after the pull request is still its to do.
