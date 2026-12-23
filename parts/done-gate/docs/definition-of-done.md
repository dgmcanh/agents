---
type: Agent Rulebook
---
# Definition of Done

This page is the stop point of every unit an agent hands over: a unit is done when its section holds. `~/.handbook/parts/done-gate/hooks/dod-gate.py` enforces it at a branch's first push, at a pull request's create, ready, and body or title edit, at a `reviewer` or `tester` spawn, and when a turn edits code and claims done without a check. A workspace adds items, never removes one.

Every unit that changes something is an item on the work board (its register rule says which units those are); its status moves with the unit, and the board's own check passes at every hand-over. Meet every item yourself. The second prover and the reviewer are never the builder: each is a fresh subagent (the `tester` and `reviewer` role cards), never a fork. At size S one fresh subagent may do both; above S they are separate agents. A PR review needs neither, and neither does a fix to agent tooling made during one: the review is the independent check, and the builder's own recorded run proves the fix. An item that names a spec or a case table applies only where the topic has one. Report only the items not met, one line each; the person is asked only for a permission or an action that leaves the machine.

## A code change

- Above size S, or on a write, secret or boundary path: a design note before the build, naming every hop a new header, status or field crosses (proxy, CORS, client package, mirror type); a structural review with no open finding after it, which for a cross-cutting rule lists every site from the source of truth, never from the diff.
- A new screen, or a change to a task's steps: the design note before the build carries the screen's task table, what comes first on the screen, the product it borrows its patterns from, and the task each control serves, with the controls that serve none cut. A fresh agent's task walk passes before hand-back. Both follow the `ui-check` skill's `references/usability.md`.
- Before the hand-back, list each place the work departs from the ask and from the user's rulings (a part left out, a variant narrowed, a ruling not applied) with its reason, and check each against their words, not your own judgment: fix it, or name it in the reply.
- At the root cause, in the layer that owns the behaviour, every mirror type and caller in the same step, every surface the spec names.
- A regression test fails on the old code by its own assertion, never a setup error, and passes on the new; new behaviour the old tree cannot load is proved by a wrong value put in for one run. No behaviour change: say so in one line instead.
- Its cases, the earlier cases it touches and the neighbours on the same code or data pass on the build the handoff names, re-run by a second prover. The builder never edits the prover's cases or runner. A `blocked` case keeps the item from `done`.
- Where the workspace keeps a `.workspace/self-review/checklist.md`: after the last code edit and before any review (the fresh reviewer, the tester, a push, a pull request), walk it over the whole diff one row at a time, run the scripts its rows name, and fix what it finds; `dod-gate.py` refuses a reviewer or tester spawn, a first push and a pull request create once each until the walk.
- Before the pull request, a fresh reviewer reads the whole diff against its spec on the workspace's review rules, and no finding is left open. The item's log line names the prover and the reviewer, and the move of an `M` or `L` item to `done` names both.
- The `manual-test` gate is green from its log totals: tests, lint, formatter, type check, front-end tests, each run through the package's own script and green only by its exit code, never by an error count read off its output, since a script can fail on warnings. A network, clock or race test passes several runs. A time limit in it comes from measured runs, never from one passing run, and moves only on those measurements, never to make a run pass: above the slowest pass and, where the test must catch a slow run, below the fastest run it must catch, near the middle of that gap. A gap with no clear room on each side needs a fake clock, not a new limit.
- A secret's raw value reaches no new output: grep every log, output and written file.
- The spec, where the topic has one, changes only when the design or a product rule did and names no file or test; each ruling is a dated line in the decision log. The board item is at `in review`, its log line naming the files and the test; it reaches `done` only after the second prover, with the evidence in the item's `evidence/`.
- Processes stopped by PID, machine files restored, prefixed test data listed or dropped.

## A test result or a defect

- `pass` rests on the observed output, file or backend row, never an exit code alone; the Evidence cell names the file, saved right after the case and never overwritten by a re-run.
- The harness is ruled out first, a fail under load, a recorder or a restart window is re-run alone before it counts, a new check is proved to fail when it should, and a failing check is never loosened: fix the seed, the harness or the product, and say which.
- The case is in the re-runnable runner, which seeds what it reads, clears what earlier runs left and writes to no shared record; a shared record it reads has its hash proved at the end of the run.
- A miss is a defect, a `spec` question, a plan error, `known`, or `on hold` with the reason. A looks-case that passed on DOM state alone says so.
- A defect is a board item, a defect that fixes its item, from the moment it is found, and carries the observed text, the expected spec line, the repro, the evidence and the cause at file and line. Its fix meets `## A code change` and names the files, the test and the rebuild. A second prover verifies it through the runner, on the named build, over every area the fix touched. Data loss and leaks first.

## A doc or spec edit

- Every status cell and every board item matches a result that says the same; an item whose cases all pass moves off `in review`.
- Every claim was checked this session and meets its bar in `~/.handbook/parts/done-gate/docs/confidence.md`; a claim you cannot raise to its bar stays out and the reply names it unconfirmed. The `writing` skill holds, the index is updated, inbound links resolve.
- A scripted rewrite copies the file first, never writes what it reads in one expression, and keeps every table cell.

## Anything that leaves the machine

A push, a pull request, a transition or a ticket in the ticket tracker, a page, a message. A local commit is not gated.

- Its units meet their sections, the gate has run, and it holds only your own work.
- The person said yes to this action and its target, or the workspace's rules hand it to agents. A ticket transition is one the workspace allows an agent, never a merge, and a close only where the workspace hands it to agents.
- No local path, no secret, no claim below its bar in `~/.handbook/parts/done-gate/docs/confidence.md`, written for someone with only the remote. A line another agent supplied is unconfirmed until you read its evidence or re-ran it; a line from memory, until you re-checked it at its source.

## A finished job or a handover

- Every unit meets its section. Every board item of the job is at `done`, `done` with its ruling as the reason, or `on hold` with its reason in the log line, none left at `in progress` or `in review` without an owner, and the board's own check passes. The report names the decisions taken alone, the unproved clauses, the items not met and what only the person can do. Nothing you started still runs.
- A change to a tool we maintain that is installed on this machine ends with its reinstall, once per request, by the last session to finish work on it, so the installed copy holds every session's change; the board rule says which session that is. Build from the newest default branch, where the workspace's build rules put a build, and reinstall by the steps the tool's agent file names, without asking.
- A case-table job ends with a final pass of every case through the runners, on one fresh build with no change after it, every derived list (changed files, coverage scope) regenerated from it, the gate green on the same tree, every failure reproduced and explained, no defect item short of `done` without its reason, and the counts of `pass`, `fail`, `known` and `blocked`.
- A job with no case table checked each claim against the code or a run, and the report says which held.
- **"Pause", or "pause at <time>", means stop working, go idle and wait for the user's next prompt, in this same session.** Until the time given, carry on, and start nothing that cannot end by it. At that time this session, its peers and its subagents stop where the tree builds, every process they started is stopped, each open item has its next step in its log line, and the user gets a short state. After that, only the user's word starts work again: a peer's message or a finished background job does not. A pause writes no park card and no handover, and keeps every claim.
- A handover stops where the tree builds, with the results in the item's `evidence/`, the park card written, and the park handover where the board cannot hold the state (the park rules say which), every item moved to where it truly stands with the next step in its log line, claims released, and nothing only in a scratchpad.
