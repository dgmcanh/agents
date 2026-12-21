# Contributing — self

**A change in this workspace lands as a commit on `main`, with no pull request.** Build it, pass its gate and commit it; the commit rule in `.claude/parts/self-conventions/rules/self-conventions.md` owns how, and when it is pushed. This page holds only the rare pull request.

## When a PR opens

Only when the user asks for one, or a work item's register fixes its branch, as passman's protocol in the workspace `CLAUDE.md` does. Then read `~/.claude/parts/contributing/docs/contributing.md` first — it is the runbook — and this page adds what is this workspace's own, winning where the two differ.

## How many PRs

**A change is one PR.** A change that needs another merged first waits for it, and its reply names what it waits on.

## Opening the PR

**Draft it, then open it.** No preview-and-wait step and no approval to wait for. The description rules in the shared runbook still hold: self-contained, no local reference. `## Why` carries no ticket key, since this workspace has no tracker.

## After opening the PR

**Record the proof locally** — the PR link, the case list with its results, the evidence captured while testing, and the reproducible steps go where the `manual-test` skill's Phase 3 puts them. There is no tracker to post it to.

## Extra checklist line

- [ ] Proof written back per the `manual-test` skill's Phase 3
