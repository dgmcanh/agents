---
name: writing
description: 'Router to the workspace writing rules. Load it before writing prose anyone else reads — adding, moving, rewriting or reviewing a doc under `docs/`, and drafting text that leaves the machine (a PR description or comment, a GitHub issue). Also load it when the user says "write to docs", "write things learnt to docs", "clean up the docs", "review this doc", or "write the PR description". Not for a reply in the chat, a commit message, a code comment or a log string — the facts-only rule in the workspace `CLAUDE.md` and the reply rules in `.claude/parts/writing/rules/writing.md` cover those.'
---

# Writing

This page routes you to the file your job needs, and adds nothing of its own.

| File | Owns |
| --- | --- |
| [.claude/parts/self-conventions/docs/doc-rules.md](../../docs/doc-rules.md) | Every doc rule, via the shared rulebook it points at: the folder taxonomy, facts only, Plain English, layout, reference direction, topic layout, findings freshness, links, open questions, sync state, number prefixes, draft docs, moving docs |
| The `agents` parts' rule files, in `.claude/rules/handbook/` | The rules every workspace shares; where a new rule goes is in [harness.md](../../../harness/rules/harness.md) |
| The self parts' rule files, in `.claude/rules/handbook/`, and [CLAUDE.md](CLAUDE.md) | What is this workspace's own: its layout, its projects and its conventions |
| `.claude/parts/writing/skills/writing/references/` | The review persona, the checklist, rewriting for plainness, how to write a rule for agents. Shared across workspaces through a symlink, so it stays free of anything one workspace owns |

## Which file for the job in front of you

| Job | Read |
| --- | --- |
| Reviewing a doc, a plan, an issue body or any prose | [../../../writing/skills/writing/references/reading-as-target-reader.md](../../../writing/skills/writing/references/reading-as-target-reader.md), then the checklist |
| About to report done on a doc, or on a draft that leaves the machine | [../../../writing/skills/writing/references/checklist.md](../../../writing/skills/writing/references/checklist.md) |
| Rewriting an existing doc for plainness | [../../../writing/skills/writing/references/rewriting-for-plainness.md](../../../writing/skills/writing/references/rewriting-for-plainness.md) |
| Writing, moving or rewriting a doc under `docs/` | `.claude/parts/self-conventions/docs/doc-rules.md`, then the steps below |
| A chat message — a thread reply, an answer to someone's questions | [../../../writing/skills/writing/references/chat-messages.md](../../../writing/skills/writing/references/chat-messages.md), then the steps below |
| A PR description or comment | [.claude/parts/self-contributing/docs/contributing.md](../../../self-contributing/docs/contributing.md), then the steps below |
| Writing or editing a rule for agents — a `CLAUDE.md` line, a skill, a part's rule file | [../../../writing/skills/writing/references/rules-for-agents.md](../../../writing/skills/writing/references/rules-for-agents.md), then the checklist |
| Testing a change | the `manual-test` skill |

## Writing a new doc

1. Read the topic's `README.md`, its `open-questions.md` and `sync-log.md` if they exist, and the docs your new one will link.
2. Follow `.claude/parts/self-conventions/docs/doc-rules.md` for the folder, the kind and the README tables.
3. Hit something undecided: interview the user (`AskUserQuestion`, batched, each option carrying its consequence). Their answer becomes a dated decision. Park in `open-questions.md` only what nobody can answer yet.
4. Run [../../../writing/skills/writing/references/checklist.md](../../../writing/skills/writing/references/checklist.md) over it and name in your reply anything you could not verify.

## Drafting text that leaves the machine

- Strip every local reference, per the ban in `CLAUDE.md`. Write "how to test" against the environment a reviewer has.
- Run [../../../writing/skills/writing/references/checklist.md](../../../writing/skills/writing/references/checklist.md) over it.
- When it is posted, and whether the user sees it first, is `.claude/parts/self-contributing/docs/contributing.md`'s call.
