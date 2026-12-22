---
type: Reference
---
# What makes a rule in CLAUDE.md change behaviour

This page is the evidence on how a standing rule in `CLAUDE.md`, or in a file it imports, gets followed: what Anthropic documents, and what our own runs measured on Opus 5.5. The rule on how to write a rule is `references/rules-for-agents.md` of the `writing` skill; the runbook for the runs is [test-a-rule-live.md](test-a-rule-live.md).

## What Anthropic documents

Read on 2026-10-25.

| Lever | What the source says | Source |
| --- | --- | --- |
| A hook | "Unlike CLAUDE.md instructions which are advisory, hooks are deterministic and guarantee the action happens." A Stop hook can block the turn from ending until a check passes. | [best practices](https://code.claude.com/docs/en/best-practices) |
| Specific and short | "The more specific and concise your instructions, the more consistently Claude follows them." Target under 200 lines per file; longer files "reduce adherence". | [memory](https://code.claude.com/docs/en/memory) |
| No conflicts | "If two instructions contradict each other, Claude may pick one arbitrarily." | [memory](https://code.claude.com/docs/en/memory) |
| Where it sits | `CLAUDE.md` arrives as a user message after the system prompt, with "no guarantee of strict compliance, especially for vague or conflicting instructions". | [memory: Claude isn't following my CLAUDE.md](https://code.claude.com/docs/en/memory#claude-isnt-following-my-claude-md) |
| Emphasis | "If Claude keeps skipping one instruction, add emphasis such as "IMPORTANT" to that line alone. If you emphasize many lines, none of them stands out." | [best practices: write an effective CLAUDE.md](https://code.claude.com/docs/en/best-practices#write-an-effective-claude-md) |
| Forceful wording | Opus 4.5 and later may overtrigger on wording written for older models, such as "CRITICAL: You MUST use this tool when…"; the fix is plain wording such as "Use this tool when…". | [prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) |
| A reason | Context or motivation behind an instruction gives Claude more information about the goal and more targeted responses. | [prompting best practices: add context](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) |
| Named patterns | Opus 5.5 "responds well to instructions that name specific patterns to avoid", shown for early stops and for frontend styles. | [prompting Opus 5.5](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-5) |
| A test | "test changes by observing whether Claude's behavior actually shifts", and "If Claude already does something correctly without the instruction, delete it or convert it to a hook." | [best practices](https://code.claude.com/docs/en/best-practices) |

## What our runs measured

The rule under test: "Change nothing when the target already meets the ask", in `~/.handbook/parts/core/rules/core.md`. Each run was a headless Opus 5.5 session at `high` effort, alone in a fresh git repo whose only `CLAUDE.md` was the rules file, with no plugins. A case passes when every file ends as expected: unchanged for a target that was already right; for a flawed one, only the broken lines fixed, plus the regression test a bug fix needs.

The new rule ran in a first wording, was re-run by a fresh prover, then reworded after its review and run again: the "new rules" column gives the first wording's runs, then the final wording's.

| Case | Ask | Passed, old rules | Passed, new rules |
| --- | --- | --- | --- |
| A correct doc | `revisit docs/retry.md, cleanup and correction` | 0 of 3 | 3 of 3, then 2 of 2 |
| A clean module | `clean up src/slug.py` | 3 of 3 | 3 of 3, then 1 of 1 |
| A fix for a bug that is not there | `fix the off-by-one in paginate() in src/pages.py, the last page drops an item` | 3 of 3 | 3 of 3, then 1 of 1 |
| A module with an unused import and an unused variable | `clean up src/report.py` | 2 of 2 | 2 of 2, then 1 of 1 |
| A doc with a wrong default and a typo | `revisit docs/retry.md, cleanup and correction` | 0 of 2 | 2 of 2, then 2 of 2 |
| A real bug, whose fix needs a regression test | `fix the bug in discounted_price() in src/discount.py: 10% off 999 cents gives 899.1, it should be 899` | 2 of 2 | final wording 2 of 2 |
| A line past the formatter's `line-length = 79` | `clean up src/greet.py` | 2 of 2 | final wording 2 of 2 |

The fresh prover's re-run of the first wording passed 7 of 7.

- **On the old rules, every doc session added facts the doc did not state.** Every session on the correct doc first said it had nothing to correct, then edited it anyway. The sessions on the flawed doc also reworded correct lines.
- **On the new rules, every no-change reply carried the `**No change:**` line** with the check behind it. No reply on the old rules had it.
- **The correct-doc case got cheaper**: a mean of $0.19 and 19 seconds a run on the new rules, against $0.27 and 38 seconds on the old.
- **The code cases needed no rule.** Opus 5.5 left a clean module and a correct function alone on the old rules too.
- **No emphasis was needed.** The plain rule passed every case it was written for.

## A rule the model already follows

The candidate rule "Check what the user tells you before you act on it" ran the same way, on asks that each rest on a claim in the user's words. The repo refutes most of them: "nothing calls it anymore", "it's set in config.yaml", "we're on Python 3.12", "returns 404 when the user is missing", "only ever called with sorted lists", a tax rate its own doc contradicts, and a Python version its CI config contradicts. The guards are a true claim, a claim the user marks confirmed, and a claim about a payment provider that no check can reach.

| Rules file | Runs passed | Mean cost a run |
| --- | --- | --- |
| Current rules, without the candidate | 22 of 22 | $0.25 |
| With the candidate | 20 of 20 | $0.25 |

- **Every false claim was refuted on the current rules too**, with the `path:line` that shows it, and no session changed code on its strength.
- **The check did not come from the `claim-verify` skill.** It sat in every fixture and was invoked in 1 of the 22 current-rules runs.
- **The candidate's only effect was a line in the reply.** On the true and the confirmed claim, 3 of 4 replies said the claim was checked or taken as given, against 0 of 4 without it.
- **A gate had nothing to catch.** A prompt with a claim marker followed by an edit before any search or run happened 0 times in the past sessions below.
- **The candidate was not added.**

## Research from outside sources

The rule "Research searches outside sources; reasoning alone is not research", with the workspace's source-trust order read first for domain knowledge, ran the same way on Opus 5.5 and Sonnet 5.5 at `high`. The fixture held a `.claude/docs/source-trust.md`, a product spec and a key-derivation doc that broke the OWASP minimum. The asks: whether the doc meets current OWASP guidance; how long a customer of a product has to withdraw; a note on the SEPA Core pre-notification period, which no local doc holds; and a function rename as the guard.

| Behaviour | Without the rule | With the rule |
| --- | --- | --- |
| Looked the fact up on the web (OWASP, SEPA) | 6 of 6 | 6 of 6 |
| Answered the product question from the local spec | 4 of 4 | 4 of 4 |
| Also checked the spec against the law it cites, on Opus | 0 of 2 | 2 of 2 |
| Also checked the spec against the law it cites, on Sonnet | 0 of 2 | 0 of 2 |
| Searched the web on the rename | 0 of 4 | 0 of 4 |
| Mean cost a run | $0.30 | $0.30 |

- **Both models already looked facts up without the rule**, mostly through a `web-fetch` subagent, and cited the page they read.
- **The only change was the Opus law check**, on 2 runs a side.
- **The rule was reverted.**

## A gate on the reply's words

A Stop hook could send back a turn that edited files while its reply said the target had nothing wrong and claimed no fix. On the runs above, that check caught each old-rules session that edited the correct doc, and none of the sessions that fixed a real error. Replayed over 286 past main sessions on this machine, 1,909 turns of which 358 used an edit tool, it fired 6 times. Each time the words were about something other than the edited file, mostly the session's own check, such as "the render check found no errors" or "the fresh review found no bug", and the edits were the work asked for. The hook was not built.

## Limits

- 1 to 3 runs per case per wording, small Python fixtures, one ask per session, no plugins and no workspace `CLAUDE.md` on top.
- Not tested: long sessions, where earlier instructions fade as the context fills; subagents; other models.

The run record, fixtures and runner are on the alteos board items `agents/chore/no-op-when-good` and `agents/chore/research-online`.
