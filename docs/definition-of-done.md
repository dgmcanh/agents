---
type: Agent Rulebook
---
# Definition of Done

This page is the stop point of every unit of work an agent hands over, whatever way the work runs: one session alone, a leader with subagents, or a crew of sessions. A unit is done when every item of its section holds. `../agents/hooks/dod-gate.py` shows the matching section at each push, pull request and tracker transition, and after a done claim that follows a code edit, and refuses what it can check. A workspace may add items, never remove one.

Terms the sections use. **The gate** is the full test suite, the linter, the formatter on your own files, the type check and the front-end tests, each read from its totals in a log file, never from an exit code alone. **A second prover** is whoever re-runs the cases without having built the change: a tester session, a fresh subagent, or your own final pass over every case on a fresh build.

## A code change

- Above size S (`docs/agents/work-size.md`), or on a write path, a secret path or a module boundary: a design note exists before the build (where the code goes, the interfaces and data shapes it changes, what it leaves out, its failure modes) and the structural review after it has no open finding.
- The behaviour matches the spec section it builds, on every surface the spec names, not only the one a case drove.
- The change sits at the root cause, in the layer that owns the behaviour, with every mirror type and every caller changed in the same step.
- A regression test fails without the change: run it once against the old code, or name why that cannot be done. A change with no behaviour change, such as a comment or a rename, says so in one line instead.
- Every case of the item passes on a fresh build, re-run by a second prover. A `blocked` case keeps the item at `built`, never `verified`.
- Every earlier case the change touches, and every neighbouring area that reads the same code or data, is found, re-read and re-run, with its expected text updated where the spec changed.
- The gate is green: no failure, no `skipped` line for a live service, no lint warning that the base does not already have, formatter clean, type check and front-end tests pass.
- A test that touches a network, a clock or a race passes several runs in a row.
- Where the change touches a secret, a credential or a log path: no secret reaches a new output path. Grep its raw value through the log, standard output, every machine-readable output and every file the run writes.
- The spec states what was built: every detail decided while building, a dated decision line per ruling, and each closed known issue deleted or narrowed.
- The status row names the files and the test.
- Nothing is left behind: every process you started is stopped by its PID, every machine file you changed is restored, and test data carries your own prefix and is listed or dropped.

## A test case result

- `pass` rests on what was observed: the output, the file on disk, the row at the backend. An exit code alone is never a pass, and a control that writes passes only on the file.
- The Evidence cell names the evidence file, saved right after the case.
- Your own harness is ruled out first (a selector, a key name, a line ending the runtime rewrote, a check stricter than the spec allows), and every new check is proved to fail when it should.
- The runner seeds everything the case reads and clears what an earlier run left; nothing is set up by hand. The case is in the re-runnable runner.
- A failing check is never loosened to pass: fix the seed, the harness or the product, and say which.
- A miss is classified: a defect (the code is wrong), a `spec` question (code and spec disagree), a plan error (code and spec agree, the case does not), `known` (on the known-issues list), or `blocked` (with the reason and who can run it).
- A result that rests on DOM state alone, where the case is about looks, says so.

## A defect

- Logged with the observed text, the expected spec line, the exact repro, the evidence, and the cause at file and line when the code shows it.
- Fixed only under `## A code change`, with the Fix cell naming the files, the test and the rebuild a re-test needs.
- Verified only under `## A re-test`, by a second prover, who also runs what the fix notice does not cover.
- Data loss and leaks go first among open defects.

## A re-test

- Runs through the runner, never as a hand replay of the steps.
- Runs on the build the result names: record its time or hash, and copy the binary before you start.
- Re-runs every case in each area the fix touched, not only the case that failed.

## A doc or spec edit

- Every status cell is backed by a result that says the same, and an item whose cases all pass moves off `built`.
- The `writing` skill's rules hold: facts only, plain English, no counting, the doc's own kind. Its index is updated and every inbound link still resolves.
- Every claim in it was checked this session. What was not reproduced stays out, and the reply names it as unconfirmed.
- A scripted rewrite copied the file first and never wrote it in the expression that read it. Table rows keep every cell.

## A commit

Checked when the commit leaves the machine, at the push or the pull request; a local commit is not gated.

- Every change in it meets `## A code change`, or `## A doc or spec edit` for a doc.
- It holds only your own work, reverts nobody else's lines, and its message follows the repo's convention.
- The person asked for it, or the workspace's rules hand that repo's commits to agents.

## A pull request or anything that leaves the machine

- Everything in it meets its unit above, and the workspace's testing gate has run.
- The person said yes to this action, naming its target.
- No local path, no secret, no unverified claim, and it reads as written for someone who has only the remote.

## A tracker transition

- The work behind it meets its unit above, and the ticket says where the evidence lives.
- It is a transition the workspace allows an agent, never a merge or a close that belongs to a person.

## A finished job

- Every unit the job touched meets its section above, and the report names each item checked and how.
- The report gives every decision taken without the person, every unproved clause, and what only the person can do.
- Nothing started for the job still runs, and cleanup runs again after any later run.

A job with a case table, such as a test sweep or a crew's run, also meets these:

- A final pass of every case runs through the runners, on a fresh folder and a single build with no product change after it, and the gate passes on the same tree. Every row has a Result.
- Every failure of the pass is explained and the explanation reproduced. A runner bug is fixed in the runner and the pass re-run.
- Every fix the notes describe is in the file, and no defect stays `open`, `fixing` or `fixed` without its reason in the report.
- The report gives the counts of `pass`, `fail`, `known` and `blocked`.
- The state file says where the work stopped.

A job with no case table, such as answering review comments or a doc fix, also meets this: each claim it acted on was checked against the code or a run, and the report says which held and which did not.

## A pause or a handover

- The item in hand is finished, or stops where the tree builds. The results are written and the state file is current.
- Claims are released, processes stopped by their PID, machine files restored.
- The traps and the doubtful results are written with their evidence in a file the next session reads, and nothing it needs lives only in a scratchpad.
