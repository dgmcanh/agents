---
type: Agent Rulebook
---
# What an agent does before and after opening a PR

This page is the standing runbook for the work around a pull request: prove the change works before the PR exists, and record the proof after it does. It sits on top of the `manual-test` skill — that skill is how you test; this page is when, around a PR.

A workspace's own `.claude/docs/pr-workflow.md` points here and adds only what is that workspace's own: how many PRs a change becomes, where the proof is posted after the PR opens, and whether opening a PR needs approval first.

## Before opening the PR

Do not open a PR on an untested change.

- **If the change has not been tested by hand, test it now.** Load the `manual-test` skill and follow it end to end. It owns what "tested" means and which paths a run covers.
- **Keep the evidence and repro steps.** Save them while testing, where the `manual-test` skill's Phase 3 puts them.
- **A fresh prover and a fresh reviewer, neither the builder, have passed it**: fresh subagents, never forks; the board item's log line names them. `definition-of-done.md` owns the rule.
- **Re-read every sentence the change writes about the code against the final diff**: a README, a doc comment, a docs page, the PR description. Each one says what the code does at the head you push, no more: a claim the code holds only in part is scoped to that part, and a stale line goes.
- **Only open the PR once the cases pass.** If a case fails or could not be run, fix it or say so — do not open the PR and hope.

## Opening the PR

- Conventional Commits.
- **The description carries no local reference** — no local file path, no `docs/` link, no local-env detail, no scratchpad note. Write "how to test" against the environment a reviewer has, never against your machine.
- **The description is bullets a reviewer scans, not paragraphs** — a paragraph hides the case the reviewer is looking for.
  - Sections: `## What`, `## Why`, `## Depends on` (only when there is a dependency), `## Tests`, `## Not in this PR`.
  - `## What` opens with one sentence naming the change. Then one bullet per behaviour or case: a short bold label, then a sentence or two, each one idea. `- **Package change without addons:** addons the new package still allows stay.`
  - Sub-bullets only for cases under one label. No sentence carries a list of clauses joined by commas — split it.
  - `## Why` is a sentence or two with the ticket key.
  - `## Tests` is one bold-led bullet per suite (`**Unit:**`, `**Integration:**`, `**By hand:**`, `**E2E:**`). A by-hand run states its setup in one line, then a `Case | Observed` table.
  - Keep every fact when you shorten. The shape changes, the content does not.

## After opening the PR — bots and CI

An open PR is not handed back until the review bots and CI are settled. **Start watching in the same turn the PR opens, without being asked, and again after every push to it.** Poll it (`gh pr checks`, `gh pr view --comments`, the review-thread API) until both are done.

- **Every bot comment gets checked, not trusted** — a claim is a lead until you verify it against the code, and against a run when the behaviour is ambiguous. A wrong or stale claim is dropped.
- **Apply the fix where the claim is valid**, then push it to the branch once the person has said yes to that push, per `## Anything that leaves the machine` in `.claude/docs/definition-of-done.md`.
- **Learn from each valid review claim you fix, a bot's or a person's.** Log it in the workspace's `.workspace/self-review/defect-log.md` through `../agents/scripts/defect-log.py`, with the step of the build that should have caught it: a checklist row, a case the `test-design` skill's lists would give, a path the `manual-test` run would take, or the review before the PR. A claim no checklist row covers gets a new row, one general question, never the PR or the incident. Where the step is a skill or a rule that lacks the class, also run the pass in `../agents/docs/harness-lesson.md` on it, where the fixed claim counts as a miss a run reproduced.
- **Resolve every thread you handled** — the valid ones you fixed and the wrong ones you dropped. Do not reply; resolving is the answer. A reply is a comment on an external system, so it still needs approval first.
- **CI goes green: act only on a failed check.** Fix a failure until the check passes; a red check is never explained away and never left for the reviewer. A check that is stuck, not failed, is skipped: stop waiting on it and name it with its state in the reply. Stuck means far past its usual run time on the default branch (`gh run list --workflow <file> --branch <default>`), or an unusual state such as queued with no runner.
- **Say what you did** in your reply: which bot claims were valid and fixed, which were wrong and why, and the final check status.

## After opening the PR — the proof

- **Record the proof**: the PR link, the case list with its results, the evidence captured while testing, and the reproducible steps. The workspace page says where it goes.
- **Anything you want on the PR itself is a draft** until the user approves it, comment by comment.
