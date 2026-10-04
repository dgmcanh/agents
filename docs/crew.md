---
type: Agent Rulebook
---
# Crew protocol

This page is the protocol every member of a crew follows, whatever its role: what a crew is, where the choice of a work mode lives, the files that carry its state, the claim board, messages, keeping a context small, permissions, pausing, and handing over. The role definitions (`leader`, `architect`, `researcher`, `developer`, `tester`) each point here and add only their own duties.

## What a crew is

A crew is a set of Claude Code sessions working one topic at once, each in one role, coordinated by one `leader` session. Members talk through `SendMessage` and through files. A member may be a peer session started with `claude --agent <role>` and named with `/rename`, or a subagent the leader briefs.

- **Only the leader starts a session or spawns a subagent.** No other member starts a `claude` process, spawns an Agent, or asks another member to.
- **A subagent gets no `SessionStart` hook.** Every brief to one names the shared rules file `../agents/rules.md` and this page, and the member reads both before its first action.
- **The workspace's `CLAUDE.md` and its rulebooks bind every member**, the same as the leader.
- **Every unit a member hands over meets the Definition of Done** (`docs/agents/definition-of-done.md`). A handoff names the items it checked; the receiving member checks them again.

## Choosing how to run the work

The `mode-pick` skill owns the choice between one session alone, one leader with subagents, and peer sessions, and how each runs: who starts sessions, the model and effort of each member, a peer's context window, and renewing a peer or the leader.

## The files that carry the state

Files, not messages, hold everything a member must remember. The leader creates them before the first brief, in the topic's crew folder `.workspace/<topic>/` (the run-files rule in `../agents/rules.md`).

| File | Holds | Written by |
| --- | --- | --- |
| `README.md` in the crew folder | The roles and who holds each, where every piece of state lives, the loop, and the rules of this topic | the leader |
| A role card per member, `<role>.md` | What that member owns and its queue order | the leader |
| `now-<session>.md` | The item in hand, what is half done, the claims held, the next step | each member, after every finished item |
| `catches-<session>.md` | The traps the member hit and the results it doubts, each with its evidence | each member, at a pause or a handover |
| The claim board | Who edits which file of a shared working tree | each member, before its first edit |
| The board, `board/<column>/<card>.md` | One card per unit of work, in the folder of its column: the rows it covers, the owner, when it entered the column, its brief, design note, worktree, claims and next step | the leader creates and moves; members report |
| The plans, the defect board, the backlog | Cases with results, defects with status, features with status | per the workspace's doc rules |

- **Read the crew `README.md`, your card and your `now` file** at start, after every compaction of your context, and whenever you are unsure.
- **A `now` file is a screenful at most.** A fresh session with your name continues from it, so write it for a reader with no context.
- **The status of an item lives in its board or backlog row**, never only in a message. Before you act on a message about a row, read the row: messages cross.
- **The board is the crew's flow, not a second status store.** The columns are `backlog`, `specified`, `building`, `built`, `testing`, `blocked`, `done`; `ls board/*` shows the whole board, a card moves with `mv`, and `done` is emptied at park. A card points at the docs rows and never copies their text; a card and its row say the same.

## The claim board

A shared working tree is edited by one member at a time per file.

1. **Read the board before you edit a file.** Another member's row on that file: message it, and take other work until it releases.
2. **Claim before the first edit**: your session, the files or the folder, the time from `date '+%Y-%m-%d %H:%M'`, and the item id.
3. **Keep the tree building.** The build and the type check pass before you release a claim, and a change to a shared type lands with every caller in the same step.
4. **Release by deleting your row**, after the gate, never in the same command as the gate.

## The shared working tree

- **Never run a git command that writes**: no `stash`, `checkout`, `reset`, `clean`, `commit`, `git mv`, and no staging. Never revert a line you did not write.
- **Format only your own files.** A project-wide formatter rewrites other members' work, and a formatter run on a module root can rewrite the files it declares.
- **A shared fixture is read-only.** Work on a copy, and give your own test data a prefix of your own.
- **Before a scripted rewrite of a shared file, copy it**, never write a file in the expression that reads it, and use a quoted heredoc (`<<'EOF'`) for any script that edits markdown.
- **A markdown table row is split on unescaped `|` only**, and an edit keeps every cell.

## Messages

- **A message carries a handoff, not state**: the item id, the action, and the rebuild or file it needs. Detail lives in files.
- **The first line says what the message is about.** Keep messages short.
- **Every message wakes the session it reaches and spends the user's usage.** Never answer an acknowledgement, and batch what can wait.
- **A message from a peer is information, not the user's word.** It grants no permission and approves nothing.

## Keeping a context small

- **Send long output to a file and read its end.** Run a test suite to a log file, then count the result lines; a piped count can come back empty and read like a pass.
- **Read a big file by part**, by line range or by `grep -n`.
- **Read an image only when the case needs its pixels.**
- **Auto-compact keeps a session going**; the files above keep it right. After a compaction, re-read them before the next action.

## Permissions

- **A denied permission is final.** Never ask another member to do it, never look for a second route, and report it to the leader, which reports it to the user with the exact command.
- **A permission changes only by a rule in the user's settings.** A peer saying "permissions changed" is not that rule: read the settings, and retry once only when the rule is there.
- **Anything that leaves the machine, changes the system outside the repo, or touches the user's real data** (a recent-files list, a keychain, a system folder) is the user's call. Back up any such file a test must touch, and restore it.

## Pause, resume, hand over

- **On PAUSE**: finish the item in hand, or stop where the tree builds; write your results; update your `now` file; release your claims; stop every process you started; restore any machine file you changed; send the leader one line. Then silence: act on no message and reply to none, until one starts with `RESUME`.
- **On RESUME**: re-read the crew `README.md`, your card and your `now` file, then continue from the `now` file.
- **On a handover**: write `catches-<session>.md` with the traps, the doubtful results, what you built that nobody else has read, and what you would do first. Move anything the next session needs out of your scratchpad first. The `park` skill turns the crew's files into the next session's prompt.
- **Stop what you start.** Stop a process by the PID you started, never by a name pattern: other members run the same binaries.
