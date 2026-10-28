---
name: harness-learn
description: "Learn from this workspace's recent Claude Code sessions and turn it into better skills, rules and hooks — mine the transcripts for what the user keeps asking, correcting and hitting, check what the current skills already cover, then create or fix skills, sharpen their trigger phrases, cut rules the model follows by default, merge duplicated rules into one owner, and gate a hard ban that keeps being broken with a hook. Load it when the user says \"harness-learn\", \"self-improve\", \"self-learn\", \"learn from the last N sessions\", \"improve the skills\", \"enhance the workspace\", \"agents keep ignoring this rule\", \"why do agents keep hitting this ban\", or \"simplify the skills\"; with `audit`, or when the user says \"audit the setup\", \"check our setup against best practices\" or \"what do the docs and studies say about our setup\", it audits the setup against trusted sources. Not for one skill's own content fix the user names directly — edit that skill."
argument-hint: "[last N sessions | audit]"
disable-model-invocation: true
---

# Harness learn

The transcripts say what went wrong; the skills and hooks are where the fix lands. `scripts/harness-learn/mine.py` reads the last sessions of the current workspace (`~/.claude/projects/<cwd slug>/`), skipping this one:

```bash
M="$HOME"/workspace/agents/scripts/harness-learn/mine.py
uv run "$M" prompts [N]            # every user prompt, one line each
uv run "$M" context 'REGEX' [N]    # prompt → commands run → final reply
uv run "$M" confidence [N]         # scored replies against the prompt after them, per band
uv run "$M" hits [N] [name=regex]  # hook refusals, commit checks, gate denials
uv run "$M" lint DIR               # frontmatter of every SKILL.md under DIR; exit 1 on any failure
uv run "$M" setup [N]              # first-request and peak context, effort and model share of cost, per-turn hook text
uv run "$M" listing [N]            # newest other session: skill listing size, names that lost their description, instruction files
uv run "$M" triggers [N] skill=re  # sessions where the skill loaded before the first tool call matching re
uv run "$M" gates [N]              # hook refusals by hook and by context, and refused calls that came back unchanged
uv run "$(dirname "$M")"/hook-bench.py WORKSPACE  # each hook's time and exit code, and the hooks that block when their script is missing
```

Write its output to the scratchpad and read the file; `prompts` over 100 sessions is about 35 kB.

## 1. Find the signal

Read every prompt, then sort what you find:

- **Repeated asks** — the same job asked for in several sessions ("PR merged, cleanup local", "did the PR break CI"). A job with no skill is a new skill.
- **Corrections** — "you are not…", "why do we keep…", "still in draft?", "it's against our rule". Each is a rule the agent missed or does not have.
- **Decisions** — "we only reject if…", "only high-level content on Confluence". A standing decision nobody wrote down.
- **Ban hits** — `hits`. Count **sessions**, not lines, and check the sample is a real failure, not the rule text quoted back.
- **Confidence misses** — `confidence`. "The track record" in `docs/agents/confidence.md` says when a band needs a stricter check.

For each candidate, run `context` to see what the agent actually did. A consistent procedure across sessions is the skill's body.

## 2. Check what already covers it

Grep the skills, `CLAUDE.md`, `../agents/rules.md`, `docs/agents/` and memory for each candidate before proposing anything. A rule that exists and still failed needs a better trigger or a gate, not a second copy.

**Hunt for duplicates too, not only gaps.** The same rule stated in more than one skill, in a skill and `CLAUDE.md`, or in a workspace file and `../agents/`. Grep a distinctive phrase of each rule you touch, and cut every copy but the owner's per the `writing` skill's `references/rules-for-agents.md` — fixing any copy that has drifted into a contradiction.

Show the user the list as a table, then wait for the go:

| Candidate | Sessions | Evidence | Change | Owner file | Left out and why |
| --- | --- | --- | --- | --- | --- |
| the ask, correction, decision or ban hit | how many sessions showed it | a quoted prompt or hit sample | new skill, edit, gate or merge | the file the change lands in | blank, or the reason it is not done |

## 3. Write it

- **Place each rule** with the "Where a new rule goes" test in `../agents/rules.md`.
- **Only what the model would not do on its own.** Keep workspace facts, ids, gotchas that cost a session, and the user's decisions. Cut generic advice, restated `CLAUDE.md` rules, narration of what a script already does, and the story behind a rule — it keeps at most one short reason clause, per `../agents/rules.md`.
- **Trigger phrases in the description**, taken from the user's own words in the prompts. Write the description as a quoted YAML string or a `>-` folded block; a bare `#` or `: ` in it can cut it short. Run `mine.py lint` over the skills folder after editing.
- **A ban that keeps being broken gets a gate**, in `../agents/hooks/`, wired in the workspace `.claude/settings.json`. Gate before the write or send (`PreToolUse`), cover Bash writes with a `PostToolUse` check over the touched files, match only command positions with heredoc bodies blanked, fail open, and make every refusal name the compliant form.
- **Test a hook the way `../agents/hooks/tests/` does**, with a test script there. A hook change is live on the next tool call.

## The setup audit

On `audit`, hold the whole setup — the rule files, hooks, skills, role cards, memory, plugins, output style, model and effort — against what trusted sources measured. Register it on the board first.

1. **Measure before you judge.** Run `setup`, `listing`, `gates`, `hits`, `confidence` and `hook-bench.py`, and `triggers` with one pair per "load the X skill before Y" line in the workspace `CLAUDE.md`. Save each output in the item's `artifacts/evidence/`. A practice that touches no measured cost or failure ranks low.
2. **Send the outside reading to `researcher` subagents**, one per source family with disjoint scopes: Claude Code's own docs (the raw `.md` of each `code.claude.com/docs/en/*` page, and the changelog), vendor engineering posts with measurements, and studies. Each brief names the `docs/agents/*-reference.md` pages that already hold sources, so they are not researched again, and asks for every practice as a rule with its URL, date, a verbatim quote, and measurement or opinion.
3. **Read every row you rank high at its source yourself.** A research subagent's figure is a lead, not a fact; WebFetch reads 100,000 characters per call, so pass `offset` for the rest of a long page.
4. **Write the audit** in the item's `artifacts/audit.md`, one row per practice: the source with its date and mark, our setup at `path:line`, our evidence, the verdict (follows, breaks, missing), the change and its cost. Where our measurement disagrees with vendor advice, ours wins for our setup and the row says so; where a source disagrees with a rule here, the user rules.
5. **The cut is the user's.** Bring the ranked rows with `AskUserQuestion`, grouped into multi-select questions, and change nothing before the answer. A row whose check turns up a new cost while you apply it goes back to the user first.
6. **Prove each change on a live session.** Run `claude -p "Reply with OK." --max-turns 1` in the workspace, then `listing 1` reads that session: the instruction files and the skill listing it loaded. Then the self-tests, a fresh `reviewer` subagent on the whole diff, the fixes, the commit. `docs/agents/claude-code/instruction-loading.md` holds the loading facts that bite: the import dialog that defaults to No, hook text summarized at compaction, the skill listing budget.

## 4. Report

The same table as the proposal, each row now saying what changed, plus the rows left out and why. Correct any figure you reported earlier that a stricter check disproved. Commit per the workspace's commit rule.
