---
type: Agent Rulebook
---
# What an agent does before and after handing in a change

This page is the standing runbook for handing in a change: prove it works before it leaves your hands, hand it in the way the workspace says, and record the proof. It sits on top of the `manual-test` skill — that skill is how you test; this page is when, around the hand-in.

A workspace's own contributing page, in its `<workspace>-contributing` part, points here and adds only what is that workspace's own: whether a change lands as a commit or as a pull request, how many PRs it becomes, where the proof goes, and whether opening a PR needs approval first.

## Before you hand in a change

Do not commit or open a PR on an untested change.

- **If the change has not been tested by hand, test it now.** Load the `manual-test` skill and follow it end to end. It owns what "tested" means and which paths a run covers.
- **Keep the evidence and repro steps.** Save them while testing, where the `manual-test` skill's Phase 3 puts them.
- **Re-read every sentence the change writes about the code against the final diff**: a README, a doc comment, a docs page, a PR description. Each one says what the code does at the head you hand in, no more: a claim the code holds only in part is scoped to that part, and a stale line goes.
- **Hand it in only once the cases pass.** If a case fails or could not be run, fix it or say so — do not hand it in and hope.
- **Commit messages are Conventional Commits.**

## When the change goes out as a pull request

- **Before it opens, a fresh reviewer, not the builder, has passed the whole diff**: a fresh subagent, never a fork. The fresh prover runs while the PR is open and gates done, not the PR; the board item's log line names both. `definition-of-done.md` owns the rule.

### The description

- **The description carries no local reference** — no local file path, no `docs/` link, no local-env detail, no scratchpad note. Write "how to test" against the environment a reviewer has, never against your machine.
- **The description is bullets a reviewer scans, not paragraphs** — a paragraph hides the case the reviewer is looking for.
  - Sections: `## What`, `## Why`, `## Depends on` (only when there is a dependency), `## Tests`, `## Not in this PR`.
  - `## What` opens with one sentence naming the change. Then one bullet per behaviour or case: a short bold label, then a sentence or two, each one idea. `- **Package change without addons:** addons the new package still allows stay.`
  - Sub-bullets only for cases under one label. No sentence carries a list of clauses joined by commas — split it.
  - `## Why` is a sentence or two, with the ticket key where the workspace has a tracker.
  - `## Tests` is one bold-led bullet per suite (`**Unit:**`, `**Integration:**`, `**By hand:**`, `**E2E:**`). A by-hand run states its setup in one line, then a `Case | Observed` table.
  - Keep every fact when you shorten. The shape changes, the content does not.

### Bots and CI, once it is open

An open PR is not handed back until the review bots and CI are settled. **Start watching in the same turn the PR opens, without being asked, and again after every push to it.** Poll it (`gh pr checks`, `gh pr view --comments`, the review-thread API) until both are done.

- **Every bot comment gets checked, not trusted** — a claim is a lead until you verify it against the code, and against a run when the behaviour is ambiguous. A wrong or stale claim is dropped.
- **Apply the fix where the claim is valid**, then push it to the branch once the person has said yes to that push, per `## Anything that leaves the machine` in `.claude/parts/done-gate/docs/definition-of-done.md`.
- **Learn from each valid review claim you fix, a bot's or a person's.** Where the step of the build that should have caught it is a skill or a rule that lacks the class, run the pass in `.claude/parts/harness/docs/harness-lesson.md` on it, where the fixed claim counts as a miss a run reproduced.
- **Resolve every thread you handled** — the valid ones you fixed and the wrong ones you dropped. Do not reply; resolving is the answer. A reply is a comment on an external system, so it still needs approval first.
- **CI goes green: act only on a failed check.** Fix a failure until the check passes; a red check is never explained away and never left for the reviewer. A check that is stuck, not failed, is skipped: stop waiting on it and name it with its state in the reply. Stuck means far past its usual run time on the default branch (`gh run list --workflow <file> --branch <default>`), or an unusual state such as queued with no runner.
- **Say what you did** in your reply: which bot claims were valid and fixed, which were wrong and why, and the final check status.

### The proof, once it is open

- **Record the proof**: the PR link, the case list with its results, the evidence captured while testing, and the reproducible steps. The workspace page says where it goes.
- **Anything you want on the PR itself is a draft** until the user approves it, comment by comment.
