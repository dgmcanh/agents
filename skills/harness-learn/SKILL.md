---
name: harness-learn
description: "Learn from this workspace's recent Claude Code sessions and audit the setup against trusted sources in one run, then turn both into better skills, rules and hooks — mine the transcripts for what the user keeps asking, correcting and hitting, measure the setup's cost and gate hits, research trusted sources, then create or fix skills, sharpen their trigger phrases, cut rules the model follows by default, merge duplicated rules into one owner, and gate a hard ban that keeps being broken with a hook. Load it when the user says \"harness-learn\", \"self-improve\", \"self-learn\", \"learn from the last N sessions\", \"improve the skills\", \"enhance the workspace\", \"agents keep ignoring this rule\", \"why do agents keep hitting this ban\", \"simplify the skills\", \"audit the setup\", \"check our setup against best practices\" or \"what do the docs and studies say about our setup\". Not for one change the user names directly (`/harness-change`)."
argument-hint: "[last N sessions]"
disable-model-invocation: true
---

# Harness learn

Every run does both jobs: it learns from the last sessions and audits the setup — every part `parts` lists, and the rule files, memory, plugins, settings, output style, model and effort — against what Claude Code now does by itself and what trusted sources measured. The transcripts and the measurements say what went wrong; the skills and hooks are where the fix lands. Register the run on the board first, and save every output below in the item's `evidence/`.

`scripts/harness-learn/mine.py` reads the last sessions of the current workspace from every Claude account (`~/.claude*/projects/<cwd slug>/`), skipping this one:

```bash
M="$HOME"/workspace/agents/scripts/harness-learn/mine.py
uv run "$M" prompts [N]            # every user prompt, one line each
uv run "$M" context 'REGEX' [N]    # prompt → commands run → final reply
uv run "$M" hits [N] [name=regex]  # hook refusals, commit checks, gate denials
uv run "$M" lint DIR               # frontmatter of every SKILL.md under DIR; exit 1 on any failure
uv run "$M" setup [N]              # first-request and peak context, effort and model share of cost, per-turn hook text
uv run "$M" listing [N]            # newest other session: skill listing size, names that lost their description, instruction files
uv run "$M" triggers [N] skill=re  # sessions where the skill loaded before the first tool call matching re
uv run "$M" gates [N]              # hook refusals by hook and by context, and refused calls that came back unchanged
uv run "$M" rules [floor]          # pairs of rule lines across every rule file that share most wording (floor 0.5)
uv run "$M" parts [N]              # every skill, command, role card, wired hook, script, doc and MCP server: size, sessions that used it, commits in 30 days
uv run "$(dirname "$M")"/hook-bench.py WORKSPACE  # each hook's time and exit code, and the hooks that block when their script is missing
```

`prompts` over 100 sessions is about 35 kB: write it to a file and read the file.

## 1. Start the outside reading

Run `parts` and save it, then send the reading first, so it runs while you mine. Start Claude Code's own `/doctor prompt-audit` beside it, in the background and in plan mode so it edits nothing: `claude -p "/doctor prompt-audit" --permission-mode plan --max-turns 80 --output-format json`, keeping the plan file it names. One `researcher` subagent per source family, with disjoint scopes: Claude Code's own docs (the raw `.md` of each `code.claude.com/docs/en/*` page, and the changelog), vendor engineering posts with measurements, studies, and the agent setups of popular GitHub repositories: the `CLAUDE.md`, `AGENTS.md` and `.claude/` skills, hooks, agents and settings of well-starred projects and of curated setup collections, read through `gh`, only the files changed since the last audit. A repo's practice is an opinion unless the repo shows what it measured, and it ranks only when unrelated repos share it. Each brief names the `.claude/docs/*-reference.md` pages that already hold sources, so they are not researched again, gives the date of the last audit item on the board so only newer sources come back, and asks for every practice as a rule with its URL, date, a verbatim quote, and measurement or opinion.

**The docs researcher also gets the `parts` output and answers for every row**: which built-in command, setting, hook feature or plugin mechanism does that part's job, in whole or in part, with the page, a verbatim quote and what the built-in leaves out. The date of the last audit does not limit this question: it reads the whole docs for a row the last `audit.md` gave no `built-in` answer, and the changelog since that audit for the rest. A brief that does not name our parts brings back practices, never replacements.

## 2. Mine and measure

Run `prompts`, `hits`, `setup`, `listing`, `gates` and `hook-bench.py`, and `triggers` with one pair per "load the X skill before Y" line in the workspace `CLAUDE.md`. Read every prompt, then sort what you find:

- **Repeated asks** — the same job asked for in several sessions ("PR merged, cleanup local", "did the PR break CI"). A job with no skill is a new skill.
- **Corrections** — "you are not…", "why do we keep…", "still in draft?", "it's against our rule". Each is a rule the agent missed or does not have.
- **Decisions** — "we only reject if…", "only high-level content on Confluence". A standing decision nobody wrote down.
- **Ban hits** — `hits` and `gates`. Count **sessions**, not lines, and check the sample is a real failure, not the rule text quoted back.
- **Setup costs** — context size, hook time, skills that lost their description, skills that loaded late. A practice that touches no measured cost or failure ranks low.
- **Parts** — every row of `parts`. A part no session used, and a part with more commits than sessions that used it, is a candidate before any session trips over it.

For each candidate, run `context` to see what the agent actually did. A consistent procedure across sessions is the skill's body.

## 3. Check what already covers it

Grep the skills, `CLAUDE.md`, `../agents/rules.md`, `.claude/docs/` and memory for each candidate before proposing anything. A rule that exists and still failed needs a better trigger or a gate, not a second copy.

**Rule on every part `parts` lists, not only the ones a session tripped over.** A part that works never shows up as a failure, so judge it by what it costs to keep against the cheapest way to get the same result, never by whether it does what it was built to do. Take the parts with the most commits and lines first. The verdict is the first that fits:

| Verdict | When | Change |
| --- | --- | --- |
| `built-in` | Claude Code does the part's job, by the docs researcher's row, read at its source | replace the part, or the piece of it the built-in covers |
| `unused` | no session in the window used it, and its row is not marked `user-invoked`, which is a skill only the user starts | a skill is never cut: fix its trigger from the words `prompts` holds for its job, and leave it as it is where no prompt asked for the job. Any other part: cut it. A hook that only runs in silence, such as a cleanup at session start, shows no use: judge it by what it guards |
| `merge` | another part does the same job | one part keeps the job |
| `keep` | none of the above | none; the `parts` row is its figure |

**Hunt for duplicates too, not only gaps, across every rule file, not only the ones you touch.** `uv run "$M" rules` lists the pairs of rule lines that share most of their wording, over `CLAUDE.md` and its imports, `.claude/docs`, the skills, the role cards and memory. Judge each pair. The same rule stated twice for the same reader is a copy: cut every copy but the owner's per the `writing` skill's `references/rules-for-agents.md`, fixing any copy that has drifted into a contradiction. These stay: an index row beside its page, a skill's summary of its own reference, a role card repeating a rule for a subagent that never loads the source, and a doc for a person beside the skill for the agent. Each copy is a row in step 4.

**Name the dead rules too**: a rule that repeats what Claude Code or the model already does, and a rule a later rule or a hook replaced. Read each line of `../agents/rules.md` and the workspace `CLAUDE.md` against the system prompt and tool descriptions this session holds, which are the running version's own, and against the defaults the Claude Code docs state. A rule that restates one is a candidate; a rule that contradicts one is a finding for the user, who rules which holds. Each is a row, and a candidate is cut only after step 6 proves the behaviour holds without it.

**Stale paths, stale commands, rule files that contradict each other, memory included, and wording written for older models are what step 1's `/doctor prompt-audit` finds.** Each finding is a row: verify it at its source, and a hunk that rewrites a skill description goes to the user, since step 5 keeps the user's trigger phrases.

**Read every outside practice you rank high at its source yourself.** A research subagent's figure is a lead, not a fact; WebFetch reads 100,000 characters per call, so pass `offset` for the rest of a long page. Where our measurement disagrees with vendor advice, ours wins for our setup and the row says so; where a source disagrees with a rule here, the user rules.

## 4. Bring the cut

**The detail goes in the item's `audit.md`**. It opens with the last line of `parts` beside the last audit's, so the size of the setup is a figure every run moves, then the count of rows per verdict, which adds up to the rows `parts` printed. Then one row per transcript candidate, per part whose verdict is not `keep`, and per outside practice:

| Candidate | Evidence | Our setup | Change and cost | Owner file | Left out and why |
| --- | --- | --- | --- | --- | --- |
| the ask, correction, decision, ban hit or practice | sessions with a quoted prompt or hit sample; or the source with its date and its mark, measurement or opinion | `path:line`, and the verdict: follows, breaks or missing | new skill, edit, gate, merge or cut, and what it costs | the file the change lands in | blank, or the reason it is not done |

**The chat gets one short table instead**, so the user can choose at a glance. One row per change, the picks first in rank order, then the rows left out. A part replaced by a built-in or cut ranks above an edit, and an edit above an addition: the smaller setup wins. Each cell is a plain phrase; quotes, `path:line` and source links stay in `audit.md`.

| # | Change | Why | Cost | Call |
| --- | --- | --- | --- | --- |
| 1 | what changes for the agent or the user, one line | `4 sessions` or the source name with its mark | what it adds or risks | `pick` |
| 2 | … | … | … | `leave` — the reason, such as already covered at a named skill |

Then `AskUserQuestion`, multi-select, one option per `pick` row named by its number and change; the tool takes at most 4 options per question, so group the picks by owner file across questions. The user can pull a `leave` row back in through "Other". Change nothing before the answer. A row whose check turns up a new cost while you apply it goes back to the user first.

## 5. Write it

- **Place each rule** with the "Where a new rule goes" test in `../agents/rules.md`.
- **Only what the model would not do on its own.** Keep workspace facts, ids, gotchas that cost a session, and the user's decisions. Cut generic advice, restated `CLAUDE.md` rules, narration of what a script already does, and the story behind a rule — it keeps at most one short reason clause, per `../agents/rules.md`.
- **Trigger phrases in the description**, taken from the user's own words in the prompts. Write the description as a quoted YAML string or a `>-` folded block; a bare `#` or `: ` in it can cut it short. Run `mine.py lint` over the skills folder after editing.
- **A ban that keeps being broken gets a gate**, in `../agents/hooks/`, wired in the workspace `.claude/settings.json`. Gate before the write or send (`PreToolUse`), cover Bash writes with a `PostToolUse` check over the touched files, match only command positions with heredoc bodies blanked, fail open, and make every refusal name the compliant form.
- **Test a hook the way `../agents/hooks/tests/` does**, with a test script there. A hook change is live on the next tool call.

## 6. Prove it

Run `claude -p "Reply with OK." --max-turns 1` in the workspace, then `listing 1` reads that session: the instruction files and the skill listing it loaded. Then the live before-and-after runs of every rule added, changed or cut, per `references/rules-for-agents.md` of the `writing` skill. A part replaced by a built-in or cut goes only after the case it was built for passes without it in such a run; a case that fails keeps the part, and the row says so. Then the self-tests, a fresh `reviewer` subagent on the whole diff, the fixes, the commit. `.claude/docs/claude-code/instruction-loading.md` holds the loading facts that bite: the import dialog that defaults to No, hook text summarized at compaction, the skill listing budget.

## 7. Report

**The same chat table, with `Call` replaced by `Outcome`**: `done` with the commit, `dropped by user`, `left out` with its reason, or `blocked` with what blocked it. Every row from step 4 stays in it, so nothing proposed goes missing. Below the table, only a correction of any figure an earlier reply gave that a stricter check disproved. Commit per the workspace's commit rule.
