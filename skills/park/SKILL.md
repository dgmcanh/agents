---
name: park
description: Park a topic — write the one file a person pastes into a fresh session so the topic carries on with nothing lost — or resume one from the board when nothing was parked. Load it when the user says "park", "park this", "park it for now", "hand this over", "write the next prompt", "wrap up the topic", "resume <topic>", "carry on with <topic>", "take over <topic>", or when a session is ending with work still open, and on "refresh yourself" or past the context threshold, when the session parks and starts its own successor. Not for a status report and not for a doc under `docs/` — this file is an instruction to the next session, and the `writing` skill owns everything that leaves the machine.
---

# Park a topic

The user is ending a session with work still open. **Park only what the board cannot hold**: a
worktree, a tree that does not build, a claim on a shared env, an open PR chain. A topic whose whole
state is on the board, in its docs and in git is handed over by the Definition of Done's handover
list alone, with no prompt, and the next session resumes it as "Resuming from the board" says. A
`<topic>.prompt.md` is deleted once its state is back on the board, so its presence means the park
still holds something.

When a park is due, write **one file** the next session starts from:

```
<workspace root>/<topic>.prompt.md
```

`<topic>` is the topic's own name, the one its `docs/` folder carries — `rig`, `dunning`,
`flow-filter`. One file per topic, overwritten every time the topic is parked, never a second one
beside it. **The workspace root is the only place it goes** — every parked topic sits together, so a
person opening the workspace sees what is open without knowing which `docs/` folders to look in.

## What it is

A prompt, not a report. It is written **to the next session in the second person**, it assumes that
session knows nothing about the topic and has read nothing, and it ends with that session able to
pick up the first job without asking the user a question.

It is a local file. It never leaves the machine, so local paths, shas and env details belong in it.

## Before you write a line

**Every fact in it is checked, this session, not remembered.** A parked topic is the one document
whose errors nobody catches — the next session believes it. So:

- Read the current state rather than quoting the state you left behind: `git status --short`,
  `git log -1`, the branch, whether anything is pushed.
- Run the checks you are going to name, read every exit code, and write the numbers they printed.
- Check the claim that agrees with what you already believe. That is the one that goes in unchecked.
- A thing you inferred and never reproduced goes in the unproved table, named as unproved, never in
  the prose.

## The shape

Not every topic needs every section, and a section with nothing true in it is left out. Keep the
order — the next session reads top to bottom and acts before it finishes. Start from
[assets/prompt-template.md](assets/prompt-template.md), which holds these headings with a placeholder
under each.

1. **Title and the one paragraph under it.** What to carry on, which workspace to paste it into,
   and the one thing that mattered most about the last run.
2. **What the thing is.** A few sentences for somebody who has never heard of it.
3. **Read first, in this order.** A numbered list of docs with, per line, why that one and what to
   look for in it. Name the ones nobody has opened. Do not summarise them — this list exists so the
   next session reads them rather than trusting your summary.
4. **Where things stand.** Repo, branch, sha, pushed or not. The checks, by name, with the exact
   command and the exact result. Which document holds the detail, so it is not re-derived here.
5. **Start here — the first jobs.** Two or three, already decided, in order, each with the reason it
   is first. This is the section that makes the file a prompt.
6. **What you meet on day one.** The live facts about the code the next session will touch: what is
   built, what a call looks like, the trap that cost this run its worst defect.
7. **Rulings in force. Do not reopen.** Decisions already paid for, each in one line.
8. **Known defects and unproved clauses.** A table: what, and where it stands. Everything owed goes
   here, including what you built and nobody else has read.
9. **The rules this run earned.** What the run learned the hard way, each with the evidence that
   earned it. Skip the ones already in a rulebook.
10. **Running the work.** The worktrees in use, what the shared checkout costs, and what the test and
    review subagents get.
11. **The rules that bind you.** Name the rulebooks and the rules that bite in the first hour; do
    not restate them. What a subagent brief must carry is `rules.md`'s.
12. **Do not.** The things a fresh session will reach for that this topic has already refused.
13. **When the design is wrong.** How this topic handles a spec that disagrees with the code.

## Rules

- **Point, do not re-derive.** Where a run document already says it, name the document and stop. This
  file carries what is *not* written down anywhere else, plus the map to what is.
- **Say who built what and who read it.** An item built and signed off by the same hands is not
  proved, and the next session has to know which ones those are.
- **Name what nobody has opened.** A plan, a block, a folder — the gaps are the most useful lines in
  the file.
- **Absolute state, never relative.** Dates, shas, counts, exact commands. "Recently", "the other
  day" and "the last one" are unreadable in a fresh session.
- **No estimates and no phases** — the `planning-work` skill owns that ban, and a parked topic is
  not the exception.
- **Overwrite the file.** Do not append a new run to the bottom — the file is the state now, and the
  history lives in the run documents and the decision log.

## Resuming from the board

On "resume <topic>", "carry on with <topic>" or "take over <topic>" with no `<topic>.prompt.md` at
the workspace root, build the state the prompt would have carried, in this order, before you take
any item. Where a prompt file exists, read it instead; it holds what the board cannot.

1. `.workspace/board/<topic>/topic.md` for the topic's `docs:` line, then that folder's `README.md`
   and the project's agent file (`AGENTS.md` or `CLAUDE.md` at the repo root) for the commands, the layout
   and how the work runs.
2. `board.py ls <topic>` for the open items; `board.py show` on the last `done` item and on each
   `blocked` or `backlog` one, for its log line and its evidence paths. The log line of the last
   item names the next step.
3. The last lines of the topic's decision log, where it has one: every ruling in force.
4. `git status --short`, `git log -3 --oneline` and the remote state of the repo; then the gate the
   agent file names, read to its exit codes.
5. Report "Where things stand" in the park's shape — repo, sha, the checks with their results, the
   open items — then take the next item by the item's own runbook.

A lesson, a trap or a fixed port the resumed session needs and finds in no doc goes into the
project's agent file or runbook in the same pass, since no park will carry it.

## Refreshing this session

On the person's "refresh yourself", or once the context passes 40 % of the window, park first, then
start the successor the way [references/refresh.md](references/refresh.md) says.

## After writing it

Tell the user the path and one line on what the next session's first job is. Do not paste the file
back into the chat.
