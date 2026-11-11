---
name: claim-verify
description: "Prove or refute a claim you were handed — a bot's theory, a ticket's root cause, a reviewer's finding, an \"already exists\", a fix somebody else says works. Load it when asked whether something is true, when a claim decides what you build next, and when you are hunting for what a change broke around it. Not for testing a change you just made — the `manual-test` skill owns that gate, and it owns whether a check bites. Also load it when the user says \"validate\", \"verify\" or \"check if it is valid\", asks \"are you sure?\", \"is this already fixed by that change?\", \"is it obsolete, right?\", \"what's the status of this ticket\", \"is it done yet?\", \"board item ID, is it done?\", \"status of this board item\", \"should it be because of that change?\", or asks to re-validate recorded issues and drop the obsolete ones."
---

# Verify a claim

You are handed a claim, not a conclusion. What the person or the bot believes is the thing under test, never the evidence. Code you read tells you where to look; the running system answers.

## Prove it

1. **Restate the claim as something that can fail.** A claim that cannot fail is not a test, it is a sentence — send it back and say so.
2. **Find it in the code first.** Exact `path:line`. "Is this ticket done?" is a claim about the code: answer it from the default branch and what is deployed, never from the tracker status alone.
3. **Check whether the behaviour is on purpose.** When the claim calls something a bug, or a ticket "still valid", the check also answers whether the code does it by design: a test that pins it, a comment, a config entry, or a commit or ticket that chose it. Name the evidence either way; a fix to on-purpose behaviour changes a decision, which is the user's to make.
4. **Check it against the business rules, every time, unasked.** Code and data show what the system does; only a rule says whether that is right. Find the rule the claim touches in the sources the workspace's `.claude/docs/source-trust.md` ranks under "What a rule is", and name the rule and its source in the report, or say that no rule covers it.
5. **Run it** where runtime behaviour is ambiguous: the real path, the real endpoint, the real rows, the real screen. The workspace `CLAUDE.md` and the `manual-test` skill own the local env and any claim protocol on it.
6. **Report what you observed** — the command, the shortest decisive output, and the `path:line` behind it.
7. **Confirmed, refuted, or unconfirmed.** A claim your check did not reach is unconfirmed, never rounded up to true.

Whether your check would have caught a failure at all is the `manual-test` skill's `references/workflow.md` — read it before you trust a pass.

## Try to break it

Beyond the claim itself, the features around it: its neighbours in the same module, the callers, the paths that share its data, whatever was working yesterday.

Cover the shapes nobody had reason to think about: empty, missing, duplicate, out of order, too large, concurrent, half-finished, retried, and the permission that should refuse.

## Reporting

- Open with the verdict. Then, per claim: what you ran, what came back, confirmed or refuted. Every refutation carries its `path:line` and the shortest line that shows it. Close with what you could not reach and why.
- **Report a count only if you counted it.** A figure that arrived in your brief is not a measurement.
- **A defect outside the claim is still a defect.** Report it, do not fix it.
- Never edit a test to make it pass, and never change production code to make a claim true — the claim is under test, not the code.
