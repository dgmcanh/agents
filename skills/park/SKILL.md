---
name: park
description: Park a topic — write the one file a person pastes into a fresh session so the topic carries on with nothing lost. Load it when the user says "park", "park this", "park it for now", "hand this over", "write the next prompt", "wrap up the topic", or when a session is ending with work still open — and when that session coordinates a crew of sessions, "park the crew", "hand the crew's work to one agent", it parks the whole crew. Not for a status report and not for a doc under `docs/` — this file is an instruction to the next session, and the `writing` skill owns everything that leaves the machine.
---

# Park a topic

The user is ending a session with work still open. Park it: write **one file** the next session
starts from:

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
order — the next session reads top to bottom and acts before it finishes.

1. **Title and the one paragraph under it.** What to carry on, which workspace to paste it into,
   which role the session takes, and the one thing that mattered most about the last run.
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
10. **Running the work.** Team or solo and why, which paths parallel agents must not share, what the
    shared checkout costs.
11. **The rules that bind you.** Name the rulebooks the hook loads and do not restate them. Name the
    handful that bite in the first hour — a subagent gets none of that hook, so any brief must name
    the shared rules file.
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
- **No estimates and no phases.** This workspace does neither, and a parked topic is not the
  exception.
- **Overwrite the file.** Do not append a new run to the bottom — the file is the state now, and the
  history lives in the run documents and the decision log.
- **Never restate a mode-scoped rule without its mode.** "Keep no `now` files" holds for a one-session crew
  and not for a peer crew; a parked prompt names the mode the next work runs in and points at
  `docs/agents/crew.md` and the `mode-pick` skill for what that mode keeps, instead of copying the rule.

## Parking a crew

When this session coordinates other sessions — peers it messages, named teammates, subagents it
briefed — the topic belongs to the crew, and the park covers the whole crew, not this session alone.
Still one file per topic.

1. **Pause every member first.** Each one finishes, or stops where the tree builds, writes down
   where it stopped, releases its claims and kills what it started, then answers in one line. Every
   message wakes a session and spends the user's usage, so keep the rounds few and never answer an
   acknowledgement.
2. **Collect from each member in a file, not a message**: the traps it hit that no doc holds yet,
   the results it is unsure of, what it built that nobody else has read, and what it would do first.
   A summary in a message loses the evidence; a file keeps it and costs one read.
3. **Move what lives in a member's scratchpad** into a tracked or persistent place before the prompt
   names it: drive scripts, runners, helper servers, a test workspace as a recipe. A scratchpad path
   in the prompt is a dependency on a session that is gone.
4. **Check each member's claims as you check your own.** A member's "verified" is a claim until the
   plan, the board (`board.py show <id>`) or the log shows it.
5. **Write the prompt for whoever comes next, solo or crew.** It names each role's open item, the
   coordination files (the board items, role cards, state files) and whether they still apply, and every
   claim or lock a member left behind. Taking the work solo also takes the testing: an item built and
   tested by the same session is not proved until a full exit pass shows it.
6. **Leave the members paused.** The prompt says which of them may be retired; parking deletes no
   session's files.

## After writing it

Tell the user the path and one line on what the next session's first job is. Do not paste the file
back into the chat.
