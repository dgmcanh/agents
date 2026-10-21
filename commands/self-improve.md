---
description: "Learn from this workspace's recent Claude Code sessions and turn it into better skills, rules and hooks — mine the transcripts for what the user keeps asking, correcting and hitting, check what the current skills already cover, then create or fix skills, sharpen their trigger phrases, cut rules the model follows by default, merge duplicated rules into one owner, and gate a hard ban that keeps being broken with a hook. Load it when the user says \"self-improve\", \"self-learn\", \"learn from the last N sessions\", \"improve the skills\", \"enhance the workspace\", \"agents keep ignoring this rule\", \"why do agents keep hitting this ban\", or \"simplify the skills\". Not for one skill's own content fix the user names directly — edit that skill."
argument-hint: "[last N sessions]"
---

# Self-improve

The transcripts say what went wrong; the skills and hooks are where the fix lands. `scripts/self-improve/mine.py` reads the last sessions of the current workspace (`~/.claude/projects/<cwd slug>/`), skipping this one:

```bash
M="$HOME"/workspace/agents/scripts/self-improve/mine.py
python3 "$M" prompts [N]            # every user prompt, one line each
python3 "$M" context 'REGEX' [N]    # prompt → commands run → final reply
python3 "$M" confidence [N]         # scored replies against the prompt after them, per band
python3 "$M" hits [N] [name=regex]  # hook refusals, commit checks, gate denials
python3 "$M" lint DIR               # frontmatter of every SKILL.md under DIR; exit 1 on any failure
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

**Hunt for duplicates too, not only gaps.** The same rule stated in more than one skill, in a skill and `CLAUDE.md`, or in a workspace file and `../agents/`. Grep a distinctive phrase of each rule you touch, and cut every copy but the owner's per `../agents/rules.md`, "Writing a rule for agents" — fixing any copy that has drifted into a contradiction.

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

## 4. Report

The same table as the proposal, each row now saying what changed, plus the rows left out and why. Correct any figure you reported earlier that a stricter check disproved. Commit only when the user says to.
