---
name: self-improve
description: "Learn from this workspace's recent Claude Code sessions and turn it into better skills, rules and hooks — mine the transcripts for what the user keeps asking, correcting and hitting, check what the current skills already cover, then create or fix skills, sharpen their trigger phrases, cut rules the model follows by default, merge duplicated rules into one owner, and gate a hard ban that keeps being broken with a hook. Load it when the user says \"self-improve\", \"self-learn\", \"learn from the last N sessions\", \"improve the skills\", \"enhance the workspace\", \"agents keep ignoring <rule>\", \"why do agents keep hitting <ban>\", or \"simplify the skills\". Not for one skill's own content fix the user names directly — edit that skill."
---

# Self-improve

The transcripts say what went wrong; the skills and hooks are where the fix lands. `mine.py` reads the last sessions of the current workspace (`~/.claude/projects/<cwd slug>/`), skipping this one:

```bash
python3 ../agents/skills/self-improve/mine.py prompts [N]            # every user prompt, one line each
python3 ../agents/skills/self-improve/mine.py context '<regex>' [N]  # prompt → commands run → final reply
python3 ../agents/skills/self-improve/mine.py hits [N] [name=regex]  # hook refusals, commit checks, gate denials
```

Write its output to the scratchpad and read the file; `prompts` over 100 sessions is about 35 kB.

## 1. Find the signal

Read every prompt, then sort what you find:

- **Repeated asks** — the same job asked for in several sessions ("PR merged, cleanup local", "did the PR break CI"). A job with no skill is a new skill.
- **Corrections** — "you are not…", "why do we keep…", "still in draft?", "it's against our rule". Each is a rule the agent missed or does not have.
- **Decisions** — "we only reject if…", "only high-level content on Confluence". A standing decision nobody wrote down.
- **Ban hits** — `hits`. Count **sessions**, not lines, and check the sample is a real failure, not the rule text quoted back.

For each candidate, run `context` to see what the agent actually did. A consistent procedure across sessions is the skill's body.

## 2. Check what already covers it

Grep the skills, `CLAUDE.md`, `../agents/rules.md`, `docs/agents/` and memory for each candidate before proposing anything. A rule that exists and still failed needs a better trigger or a gate, not a second copy.

**Hunt for duplicates too, not only gaps.** The same rule stated in more than one skill, in a skill and `CLAUDE.md`, or in a workspace file and `../agents/` — for example the `docker logs --since` trap in both `local-up` and `local-watch`. Grep a distinctive phrase of each rule you touch. Keep the one owner the "Writing a rule for agents" section names, cut the others to a pointer or nothing, and fix any copy that has drifted into a contradiction (such as `writing` still saying "wait for the go-ahead" after `CLAUDE.md` moved to ask-once).

Show the user the list — new skills, edits, gates, duplicates to merge — and what you are leaving out, then wait for the go.

## 3. Write it

- **One owner per rule** (`../agents/rules.md`, "Writing a rule for agents"). A rule naming one workspace goes in that workspace; the rest go in `../agents/`.
- **Only what the model would not do on its own.** Keep workspace facts, ids, gotchas that cost a session, and the user's decisions. Cut generic advice, restated `CLAUDE.md` rules, narration of what a script already does, and dated war stories beyond the one-line lesson.
- **Trigger phrases in the description**, taken from the user's own words in the prompts. Quote the description as a YAML string; a bare `#` or `: ` in it can cut it short, so parse every frontmatter after editing.
- **A ban that keeps being broken gets a gate**, in `../agents/hooks/`, wired in the workspace `.claude/settings.json`. Gate before the write or send (`PreToolUse`), cover Bash writes with a `PostToolUse` check over the touched files, match only command positions with heredoc bodies blanked, fail open, and make every refusal name the compliant form.
- **Test a hook on synthetic stdin from a file**, never `echo` (zsh expands `\n` and the hook fails open on bad JSON). A test whose Bash line names a banned command is refused by the guard itself — put it in a script file. A hook change is live on the next tool call.

## 4. Report

Per change: what the sessions showed (sessions, not guesses), what changed, what was left and why. Correct any figure you reported earlier that a stricter check disproved. Commit only when the user says to.
