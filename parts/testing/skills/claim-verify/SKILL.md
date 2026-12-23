---
name: claim-verify
description: >-
  "Is it done?", "is it true?", "is it a bug?" — the one pass that proves or refutes a claim and answers `valid` or
  `invalid` with the reason: a board item's or ticket's "done", a bot's theory, a ticket's root cause, a review or
  hunt finding, an "already exists". Load it when a claim decides what you do next, when another skill sends you
  here, when you hunt for what a change broke around it, and on "verify", "validate", "are you sure?", "is it done
  yet?", "is this already fixed by that change?", "re-validate the issues". Not for testing your own change
  (`manual-test`).
---

# Verify a claim

The claim is under test, whoever made it: a person, a bot, a ticket or an earlier step of yours. This page owns the checks and the verdict. A skill that judges findings loads it, and adds only how to get the evidence in its field and what to do with the verdict.

## The pass

Take the checks in order. The first one that proves the claim false settles it as `invalid`, and the rest are skipped.

1. **State the claim as one line that can fail.** Split a finding that holds several, such as the symptom, the cause and the fix: each gets its own verdict. A line that cannot fail goes back to whoever made it.
2. **Look it up**: the board, the ticket tracker with its closed tickets, the open pull requests, the commits since, past findings. A match is named beside the verdict and never decides it.
3. **Find it** at its exact `path:line`, on the version the claim is about. "Is it done?" is answered from the default branch and what is deployed, never from a ticket's status alone.
4. **Prove it**: run the real path, or trace it end to end to its `path:line` when no run can reach it. Open each function on that path; its name proves nothing.
5. **Rule out your own check**: a mock's answer, the driver, a stale build, a query that cannot see the failure. "Shapes that are not a bug" in [references/false-findings.md](references/false-findings.md) has the usual ones. Vendor behaviour is read in the vendor's docs, never from a mock. Before you trust a pass, ask whether the check could have failed at all: the `manual-test` skill's `references/workflow.md` says how.
6. **Check the rule.** Name the business rule the claim touches and its source, ranked by the workspace's `.claude/docs/source-trust.md` under "What a rule is", or say that none covers it.
7. **Try to refute it**: look for the guard, the caller, the constraint or the other cause that would make it false.

A claim that something is a bug also takes these:

8. **Is it on purpose?** A test, a comment, a config entry, a commit, a ticket, a wiki page or a chat decision that chose the behaviour makes the claim `invalid`; name it. Other code that does the same is no choice. A choice older than the rule it breaks does not count, nor does one made by the change under review: its own test, comment or commit.
9. **Does it matter?** Name what real thing sets it off, and who loses what. Real is a caller, one outside the workspace such as a partner, a vendor or anyone on a public route included, a job, a retry, a replay, an outage, an overlap of sources you can name, a step a person takes on a screen or from a runbook, or stored rows. With no trigger or no loss the claim is `invalid`; "Shapes nobody meets" in the same reference has the usual ones. A claim about money, lost data, access or personal data fails this check only when a guard you read stops every path, or no writer can produce the case: a call by hand keeps it, and 0 cases in production does not close it.

## The verdict

| Verdict | When | The why names |
| --- | --- | --- |
| `valid` | every check holds | the proof; for a bug, who is hit and how, or that nothing reaches it today and what would |
| `invalid` | a check failed | the check, and the guard, the choice, the faulty test or the missing trigger you read |
| `not verified` | the deciding check is out of reach, or right and wrong hang on a rule no source states | the check that would settle it and why it cannot run here, or the rule's owner |

`invalid` needs its evidence as much as `valid` does. `not verified` is never a way out of a check you can run now.

```text
<valid | invalid | not verified>: <the claim, in one line>
Why: <the reason, with its path:line, its source or the shortest output>
Checked: <what you ran or read>
Known: <the ticket or item that already tracks it; left out when none>
```

- **Report a count only if you counted it.**
- **A defect outside the claim is still a defect**: report it, do not fix it.
- **Never edit a test or production code to make a claim true.**

## What an earlier step hands in

It hands in the claim as one line, and pointers to what it saw: the `path:line`, the command, the saved output, the version. It leaves out its verdict, its reasoning, its severity and its score, and never puts a summary in place of the output, since a verifier leans towards a conclusion it is shown.

- **A pointer saves the search, never the check.** Open or run again each fact your verdict rests on.
- **A handed "none found" is searched again**: a search that was too narrow reads the same as a real absence.
- **A conclusion that comes with the claim**, such as a bot's root cause, is read last: settle your own answer first, then compare.

## Look around the claim

For a claim that work is done or a bug is fixed, and when you hunt for what a change broke, cover its neighbours in the same module, the callers, the paths that share its data and what worked yesterday, with the shapes nobody had reason to think about: empty, missing, duplicate, out of order, too large, concurrent, half-finished, retried, and the permission that should refuse.
