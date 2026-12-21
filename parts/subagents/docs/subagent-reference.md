---
type: Reference
---
# Subagents

This page is a reference on when a subagent helps a coding agent: what the vendors document, what studies measured, what issues users filed against Claude Code, and what our own runs and usage showed. Each claim below was read at its source on 2026-10-24.

## What the vendors document

| Source | Date | What it says |
| --- | --- | --- |
| [Claude Code: subagents](https://code.claude.com/docs/en/sub-agents) | live doc | Use the main conversation when "Multiple phases share significant context, such as planning, implementation, and testing". "Explore and Plan start without your CLAUDE.md files and the git status snapshot". Fork mode is on by default, and a fork "inherits the parent conversation instead of starting fresh". |
| [Claude Code: best practices](https://code.claude.com/docs/en/best-practices) | live doc | "A fresh context improves code review since Claude won't be biased toward code it just wrote." A reviewer asked for gaps "will usually report some, even when the work is sound": ask it only for gaps in correctness or the stated requirements. The page also tells you to "use subagents to investigate X" in a codebase, and `/batch` splits a change across 5 to 30 subagents, each in its own worktree. |
| [Cognition: multi-agents that work](https://cognition.com/blog/multi-agents-working) | 2026-04-22 | Agents add intelligence "while writes stay single-threaded". Working subagents are "readonly", such as web search and code search. Review works "best when the coding and review agents do not share any context beforehand". Devin Review "catches an average of 2 bugs per PR, of which roughly 58% are severe". |

## What studies measured

| Study | Date and venue | Result |
| --- | --- | --- |
| [Google Research: scaling agent systems](https://research.google/blog/towards-a-science-of-scaling-agent-systems-when-and-why-agent-systems-work/) | 2026-01-28 | On sequential tasks, "every multi-agent variant we tested degraded performance by 39-70%". On parallelizable tasks, centralized coordination gained 80.9% over a single agent. Independent agents amplified errors 17.2x, centralized ones 4.4x. |
| [Song: cross-model review](https://arxiv.org/abs/2610.01471) | 2026-10-01, preprint by one person | A top-tier cross-model reviewer is not significantly different in F1 from a same-model review in a fresh session. One fresh same-model review plus one cross-model review found 56.7% of planted errors; two fresh same-model reviews found 42.7% (Holm-adjusted p=.006). |
| [Xiang et al.: Claude and Codex reviewing each other](https://arxiv.org/abs/2607.21656) | 2026-07-22, KDD'26 Agentic SE workshop | Claude reviewing its own drafts left their 91.4% pass rate unchanged. Codex reviewing Claude drafts dropped it to 82.8%. Claude reviewing Codex drafts raised theirs from 71.6% to 89.7%. |

## Issues filed against Claude Code

| Issue | Date | What happened |
| --- | --- | --- |
| [#52216](https://github.com/anthropics/claude-code/issues/52216) | 2026-04-23 | An Explore subagent under Opus 4.7 missed bugs that a `grep` finds; the main session redid the work. |
| [#27645](https://github.com/anthropics/claude-code/issues/27645) | 2026-02-22 | Asked to fix failing tests, Claude kept spawning subagents for small batches, and each one re-read files the main conversation had already read. |

## Our runs

- **The replay of 2026-10-04, on one of the user's desktop app codebases.** On the same features, a leader session that gave design, build and test to subagents used 4.0x the output tokens, 6.4x the cache reads and 2.5x the wall-clock time of one session working alone. Its tester and reviewer subagents found a data loss, a secret leak and a parser defect that the single session shipped.
- **Usage over the 30 days to 2026-10-24**, every `~/workspace` project on one machine. Subagents took 49% of the cost index. Of the subagent share:

| Kind of job | Share |
| --- | --- |
| build, fix or doc edit | 36% |
| test | 26% |
| review | 13% |
| local code or doc reading | 11% |
| research in outside sources | 8% |
| claim check against local code | 4% |
| design or ruling | 2% |

- **The cost index** sums each request's final token counts from the transcripts, weighted input 1, cache write 1.25, cache read 0.1 and output 5, times a model weight of Opus 5, Sonnet 3 and Haiku 1. The kind of job comes from each subagent's role and description. The script and its output are on the alteos board item `agents/investigation/subagent-scope`.
