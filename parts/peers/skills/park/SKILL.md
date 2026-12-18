---
name: park
description: >-
  Park a topic: write the root card `TOPIC.prompt.md` with the line to paste, plus a board handover when the
  board cannot hold the state; or unpark one. Load it on "park", "hand this over", "write the next prompt",
  "wrap up the topic", "unpark/resume/carry on with TOPIC", or when a session ends with work open. Not for a
  status report or a `docs/` doc.
---

# Park a topic

The user is ending a session with work still open. Every park writes the **card**. A park writes the
**handover** too, when the board cannot hold the state.

| File | Where | For | Written | Deleted |
| --- | --- | --- | --- | --- |
| The card | `<workspace root>/<topic>.prompt.md`; for one ticket's work whose topic has no card, `<KEY>-<slug>.prompt.md` (`ABC-123-refund-key.prompt.md`) | The person: the topic is still open, and the line to paste | At every park | When its ticket's or topic's work is done, by the session that closes its last open item |
| The handover | `.workspace/board/artifacts/<topic>/handover.md` | The next session: the state the board cannot hold | When there is such state: a worktree, a tree that does not build, a claim on a shared env, an open PR chain | Once its state is back on the board |

`<topic>` is the topic's own name, the one its `docs/` folder carries — `rig`, `dunning`,
`flow-filter`. One card per ticket, or per topic for work with no ticket, and one handover per
topic, each overwritten at every park, never a second one beside it. **A ticket whose topic already
has a card parks on that card**: add its lines there, never a ticket card beside it. **The workspace root is the
only place a card goes**, so every open topic sits together. A topic whose whole state is on the
board, in its docs and in git gets the card alone, and the Definition of Done's handover list holds
the rest.

**Every park ends with `qboard park <topic>`**, after the card and any handover are written: it holds
each open item of the topic `on hold` with reason `parked`, owner kept, and keeps the handover at its
path. A topic with no open item has nothing to park, so its card goes instead. **The card is
deleted once `qboard ls <topic>` lists no open item**, by the session whose move left it so, with an
`rm` of that one file in a Bash call of its own; qboard deletes the handover itself at that move.

## The card

A reminder for the person, not a state report. It holds these and nothing else; start from
[assets/card-template.md](assets/card-template.md).

1. **The line to paste**, in a code block: `unpark <topic>`, or `unpark <topic>: <item id>` when
   only some items of a wide topic are open. A ticket's card still names its topic, since the
   handover lives under it.
2. **What the topic is about**, short enough for a person who forgot it to read at a glance, with
   the park date in the heading.
3. **The scope**, one line under it: the repo paths or services the work may touch, and what it
   leaves out when the board topic or its docs folder is wider than the work (`scope:
   tools/bank-mock/ and its CI only; the payment service's own defects are out`). The session that
   unparks reads "the topic" as this line.
4. **The work that left the machine**: one line per ticket, pull request, page, post or deploy,
   each as `[name](url)` with its state now (`In Progress`, `merged`, `open, 2 approvals`). A topic
   with nothing outside the machine says so in one line.

- **Every state on it is read this session**: the ticket's status, the PR's state. Local paths,
  commands, checks and next steps stay out; they are the handover's and the board's.
- **Overwrite the card at every park, keeping each line of the old one whose work is still open** —
  more than one session can park the same topic.

## The handover

A prompt, not a report. It is written **to the next session in the second person**, it assumes that
session knows nothing about the topic and has read nothing, and it ends with that session able to
pick up the first job without asking the user a question.

It is a local file. It never leaves the machine, so local paths, shas and env details belong in it.

### Before you write a line

**Every fact in it is checked, this session, not remembered.** A handover is the one document whose
errors nobody catches — the next session believes it. So:

- Read the current state rather than quoting the state you left behind: `git status --short`,
  `git log -1`, the branch, whether anything is pushed.
- Run the checks you are going to name, read every exit code, and write the numbers they printed.
- Check the claim that agrees with what you already believe. That is the one that goes in unchecked.
- A thing you inferred and never reproduced goes in the unproved table, named as unproved, never in
  the prose.

### The shape

Not every topic needs every section, and a section with nothing true in it is left out. Keep the
order — the next session reads top to bottom and acts before it finishes. Start from
[assets/handover-template.md](assets/handover-template.md), which holds these headings with a
placeholder under each.

1. **Title and the one paragraph under it.** What to carry on, and the one thing that mattered most
   about the last run.
2. **What the thing is.** Short, for somebody who has never heard of it.
3. **Read first, in this order.** A numbered list of docs with, per line, why that one and what to
   look for in it. Name the ones nobody has opened. Do not summarise them — this list exists so the
   next session reads them rather than trusting your summary.
4. **Where things stand.** Repo, branch, sha, pushed or not. The checks, by name, with the exact
   command and the exact result. Which document holds the detail, so it is not re-derived here.
5. **Start here — the first jobs.** Already decided, in order, each with the reason it is first.
   This is the section that makes the file a prompt.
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
    not restate them. What a subagent brief must carry is `.claude/parts/subagents/rules/subagents.md`'s.
12. **Do not.** The things a fresh session will reach for that this topic has already refused.
13. **When the design is wrong.** How this topic handles a spec that disagrees with the code.

### Rules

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
- **Overwrite the file, keeping the state of every item still open that another session parked.** Do
  not append a new run to the bottom — the file is the state now, and the history lives in the run
  documents and the decision log.

## Unparking

On "unpark <topic>", "resume <topic>", "carry on with <topic>" or "take over <topic>", build the state
in this order before you take any item. Say "unpark" when you name the trigger to a person: "resume"
reads as Claude Code's `/resume`. A line that names items (`unpark <topic>: <item id>`) limits the
work to those items, and the card's scope line limits it the same way: work outside it waits for the
person's yes, even when the board topic or its docs list it.
A yes the card or the handover passes on covers only the local actions it names. An outward write (a
Jira or Confluence write, a Slack post, a push, stopping a peer an earlier session started) needs the
person's word in this session, naming the action and its target: auto mode refuses a passed-on yes.

1. `qboard unpark <topic>`: it puts each parked item back where it stood and prints the handover,
   where one exists. Read the handover first, then check each state it names before you trust it.
2. `qboard topic <topic>` for the topic's `docs:` line, then that folder's `README.md`
   and the project's agent file (`AGENTS.md` or `CLAUDE.md` at the repo root) for the commands, the
   layout and how the work runs.
3. `qboard ls <topic>` for the open items; `qboard show` on the last `done` item and on each
   `on hold` or `todo` one, for its log line and its evidence paths. The log line of the last
   item names the next step.
4. The last lines of the topic's decision log, where it has one: every ruling in force.
5. `git status --short`, `git log -3 --oneline` and the remote state of the repo; then the gate the
   agent file names, read to its exit codes.
6. Report "Where things stand" in the handover's shape — repo, sha, the checks with their results,
   the open items — then take the next item by the item's own runbook. Delete the handover once its
   state is back on the board. The card stays until its ticket's or topic's work is done.

A lesson, a trap or a fixed port the unparked session needs and finds in no doc goes into the
project's agent file or runbook in the same pass, since no handover will carry it.

## After writing it

Tell the user the card's path and one line on what the next session's first job is. Do not paste the
card or the handover back into the chat.
