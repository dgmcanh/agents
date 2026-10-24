---
type: Agent Rulebook
---
# Confidence score

This page is the rulebook for the confidence score on everything an agent hands over: what the score means, the bands, the bands for a change, where the line goes, what a low score triggers, and the track record.

## What the score means

The score is the chance, from 0 to 100, that a claim is right. For a change, the claim is that it works as the task asks and breaks nothing near it.

- **Scope the claim before you score it**: what the code does, what a running system does, or what the rule is. Each has its own owning source.
- **The strongest check you ran this session picks the band. Your judgment picks the place inside it.** A stated LLM confidence with no check behind it clusters at 80 to 100 and runs above the hit rate ([llm-confidence-reference.md](llm-confidence-reference.md)).
- **Go lower inside the band** when sources disagree, when the check could miss (a grep narrower than the claim), or when the fact is about a system that changed after you read it: a deploy, a merge, a config change.
- **A check a subagent ran counts as yours once you read its evidence.** Its report alone is a source below the owning one.

## The bands

| Band | The check behind the claim |
| --- | --- |
| 95-100 | Run this session on what the claim is about, and the check bites, as the `manual-test` skill's `references/workflow.md` defines it: a test that fails on the old code, a repro, a query result. |
| 85-94 | Read end to end this session at the owning source: the code path traced for what the code does, the owner's page for a rule, the vendor doc for a library. |
| 70-84 | Read this session at a source below the owning one, or read in part with the rest inferred. A run whose check does not bite counts here. |
| 50-69 | From memory, not read this session. A fact about code, a tool or an API stays here however sure it feels. |
| 0-49 | No source, not even memory. Run the check; only where it is out of reach, write the claim as `unknown` in the answer and leave it out of NN. |

- **A run counts for the system it ran on.** A claim about production is run on production, or on a copy that runs the deployed commit with the production configuration. A claim about the code is run on the code under test.
- **The owning source is the most trusted source in the workspace's source trust order that states the fact as scoped**, where the workspace has one, at `docs/agents/source-trust.md`. A workspace with none takes the source that defines the fact: the code for what the code does, the owner's page for a rule, the vendor doc for a library.

## A change

A change is scored by this table only.

| Band | What ran |
| --- | --- |
| 95-100 | The regression-test and second-prover items of `## A code change` in [definition-of-done.md](definition-of-done.md) hold. |
| 85-94 | The test fails on the old code, and the manual run covered the change only. Or the manual run of the change and its neighbours passed, and no test was shown to fail on the old code. |
| 70-84 | Anything less that still ran: tests that pass with none shown to fail on the old code, a manual run of the change only, or a test that fails on the old code with no manual run. |
| 50-69 | Nothing ran. |
| 0-49 | A test or the build fails. |

## Where the line goes

- **Every reply that ends a turn carries one line**: `**Confidence:** NN — <the check behind it>`. NN is the lowest score of the claims the answer rests on. NN comes right after the label, before any score for a single claim: `**Confidence:** 65 — the design was not tried; 90 for the research, each fact read at its source`.
- **A finding in a list carries its own score at its end**, as `(NN — <the check>)`, never as a second `**Confidence:**` line: a review, a bug hunt, a claim check.
- **A doc or a change carries its score in the reply that hands it over**, not in its own text. Text that leaves the machine carries none.
- **A doc and text that leaves the machine hold a claim only at its bar**: 85 or above for what the code does or what a rule is, 95 or above, from a run, for what a running system does. A claim you cannot raise to its bar stays out, and the reply names it unconfirmed.
- **A subagent's report carries the line too.**

## What a low score triggers

- **Raise a score below 85, or below its bar in a doc or text that leaves the machine, before the reply ends.** Run the check that reaches the bar and score again: read the owning source end to end, read a subagent's evidence, or run the claim on the system it is about.
- **Name a claim unconfirmed only when its check is out of reach**: this session has no access to the system, a person has to act first, the user ruled the check out, or the check is already running in the background. Name the blocker and the check that would raise the score. A check you could run now is never a blocker.
- **`../agents/hooks/confidence-gate.py` sends a reply under 85 back once per turn** with this rule.

## The track record

- **`mine.py confidence [N]`, in the `/harness-learn` command, pairs each scored reply of the last N sessions with the prompt after it.** A prompt that corrects the reply counts as a miss. It prints the kept rate per band, the Brier score against a constant guess, and the corrections.
- **The kept rate is a rough figure.** A wrong claim nobody named counts as kept, and a prompt the regex takes for a correction counts as a miss. Check the printed corrections, and label a sample of kept replies by hand, before you change a band.
- **A band whose kept rate stays below its lowest score over more than 30 scored replies in that band needs a stricter check**: a kept rate under 85% for 85-94, say. Change its row in the bands table, never the scores alone.
