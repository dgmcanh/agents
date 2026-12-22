---
name: harness-learn
description: "Learn from this workspace's recent Claude Code sessions and audit the setup against trusted sources in one run, then turn both into better skills, rules and hooks — mine the transcripts for what the user keeps asking, correcting and hitting, measure the setup's cost and gate hits, research trusted sources, then create or fix skills, sharpen their trigger phrases, cut rules the model follows by default, merge duplicated rules into one owner, and gate a hard ban that keeps being broken with a hook. Load it when the user says \"harness-learn\", \"self-improve\", \"self-learn\", \"learn from the last N sessions\", \"improve the skills\", \"enhance the workspace\", \"agents keep ignoring this rule\", \"why do agents keep hitting this ban\", \"simplify the skills\", \"audit the setup\", \"check our setup against best practices\" or \"what do the docs and studies say about our setup\". Not for one change the user names directly (`/harness-change`)."
argument-hint: "[last N sessions]"
disable-model-invocation: true
---

# Harness learn

Every run does both jobs: it learns from the last sessions and audits the setup — every part on in either scope, `on: true` in `handbook list --json`, and the rule files, memory, plugins, settings, output style, model and effort — against what Claude Code now does by itself and what trusted sources measured. The transcripts and the measurements say what went wrong; the skills and hooks are where the fix lands. Register the run on the board first, and save every output below in the item's `evidence/`.

`scripts/harness-learn/mine.py` reads the last sessions of the current workspace from every Claude account (`~/.claude*/projects/<cwd slug>/`), skipping this one:

```bash
M=~/.handbook/parts/harness/scripts/harness-learn/mine.py  # from the workspace root
uv run "$M" prompts [N]            # every user prompt, one line each
uv run "$M" context 'REGEX' [N]    # prompt → commands run → final reply
uv run "$M" hits [N] [name=regex]  # hook refusals, commit checks, gate denials
uv run "$M" setup [N]              # first-request and peak context, effort and model share of cost, per-turn hook text
uv run "$M" listing [N]            # newest other session: skill listing size, names that lost their description, instruction files
uv run "$M" triggers [N] skill=re  # sessions where the skill loaded before the first tool call matching re
uv run "$M" gates [N]              # hook refusals by hook and by context, and refused calls that came back unchanged
uv run "$M" rules [floor]          # pairs of rule lines across every rule file that share most wording (floor 0.5)
uv run "$(dirname "$M")"/hook-bench.py WORKSPACE  # each hook's time and exit code, and the hooks that block when their script is missing
uv run "$(dirname "$M")"/hook-bench.py ~          # the same for the hooks of the user scope
uv run "$M" use [N] > <file> 2>&1  # every piece the parts on bring, from handbook in both scopes: size, sessions that used it, commits in 30 days
handbook list --json; handbook --user list --json        # every part of each scope: source, on or off, description
handbook show <part> --json                          # a part's surfaces, its files, what it needs and what needs it
handbook status --json                               # `external`, what no part brings, and the hand edits, in both scopes
```

`prompts` over 100 sessions is about 35 kB: write it to a file and read the file.

## 1. Start the outside reading

Run `use` with `2>&1`, so its notes are kept beside its rows, `handbook list --json` for both scopes and `handbook status --json`, and save them, then send the reading first, so it runs while you mine. Start Claude Code's own `/doctor prompt-audit` beside it, in the background and in plan mode so it edits nothing: `claude -p "/doctor prompt-audit" --permission-mode plan --max-turns 80 --output-format json`, keeping the plan file it names, and the same once per parts folder, `"/doctor prompt-audit <parts folder>"` for the folder each source's parts sit in (`handbook show <part> --json` gives a part's `dir`), since the default run skips the skills and role cards `.claude/` holds as links. One `researcher` subagent per source family, with disjoint scopes: Claude Code's own docs (the raw `.md` of each `code.claude.com/docs/en/*` page, and the changelog), vendor engineering posts with measurements, studies, and the agent setups of popular GitHub repositories: the `CLAUDE.md`, `AGENTS.md` and `.claude/` skills, hooks, agents and settings of well-starred projects and of curated setup collections, read through `gh`, only the files changed since the last audit. A repo's practice is an opinion unless the repo shows what it measured, and it ranks only when unrelated repos share it. Each brief names the `~/.handbook/parts/*/docs/**/*-reference.md` pages that already hold sources, so they are not researched again, gives the date of the last audit item on the board so only newer sources come back, and asks for every practice as a rule with its URL, date, a verbatim quote, and measurement or opinion.

**The docs researcher also gets the `use` output and answers for every row**: which built-in command, setting, hook feature or plugin mechanism does that part's job, in whole or in part, with the page, a verbatim quote and what the built-in leaves out. The date of the last audit does not limit this question: it reads the whole docs for a row the last `audit.md` gave no `built-in` answer, and the changelog since that audit for the rest. A brief that does not name our parts brings back practices, never replacements.

## 2. Mine and measure

Run `prompts`, `hits`, `setup`, `listing`, `gates` and `hook-bench.py`, and `triggers` with one pair per "load the X skill before Y" line in the workspace `CLAUDE.md`. Read every prompt, then sort what you find:

- **Repeated asks** — the same job asked for in several sessions ("PR merged, cleanup local", "did the PR break CI"). A job with no skill is a new skill.
- **Corrections** — "you are not…", "why do we keep…", "still in draft?", "it's against our rule". Each is a rule the agent missed or does not have.
- **Decisions** — "we only reject if…", "only high-level content on the wiki". A standing decision nobody wrote down.
- **Ban hits** — `hits` and `gates`. Count **sessions**, not lines, and check the sample is a real failure, not the rule text quoted back.
- **Setup costs** — context size, hook time, skills that lost their description, skills that loaded late. A practice that touches no measured cost or failure ranks low.
- **Parts** — every row of `use`, and every external piece `handbook status` lists. A piece no session used, and a piece with more commits than sessions that used it, is a candidate before any session trips over it; an external piece is a candidate for a part or for deletion, but one Handbook will not adopt (a hook whose type is not `command`, a group of several hooks, a hook the `[[hook]]` edit in step 3 leaves to the person, a grant) is a `leave` row naming the person's action, and one `installed by` an app is that app's: a `leave` row, never moved or deleted.

For each candidate, run `context` to see what the agent actually did. A consistent procedure across sessions is the skill's body.

## 3. Check what already covers it

For each candidate, before proposing anything, run on its words:

```bash
handbook find '<word>'   # every part file and manifest entry of both scopes that already touches it
```

Then read each external piece `handbook status` lists in both scopes, the scope's own `CLAUDE.md` and memory. A rule that exists and still failed needs a better trigger or a gate, not a second copy.

**Rule on every `use` row, each piece of a part on in either scope, not only the ones a session tripped over.** Each note of `use` is a gap in the measure, not a piece: a `handbook show … failed` or an `is missing` note goes to `handbook check`, and a hook that `has no script` is already in its part, in the scope the note names (`(user)` is `handbook --user`): its row in step 4 proposes, for step 5 to make after the answer, that its `[[hook]]`, in `part.toml` of the `dir` `handbook show <part> --json` gives, gets `script` set to the file's path in the `dir`, copied into that `dir`'s `hooks/` first only when it lies outside the `dir`, `run` set to the command's own words before the file (none for an executable run bare), and `gate = true` when the hook refuses calls; a command that runs no file of its own, or has a shell operator (`&&`, `||`, `;`, `|`) before its file or any word after it, is instead the person's pick of a wrapper script or leaving it unmeasured. Step 5 then runs `handbook check` and `apply` in that scope and deletes no file, since a held apply keeps the old command running. A part off here is judged in the workspace that has it on, by that workspace's own run. A part that works never shows up as a failure, so judge it by what it costs to keep against the cheapest way to get the same result, never by whether it does what it was built to do. Take the pieces with the most commits and lines first. The verdict is the first that fits:

| Verdict | When | Change |
| --- | --- | --- |
| `built-in` | Claude Code does the part's job, by the docs researcher's row, read at its source | replace the part, or the piece of it the built-in covers |
| `unused` | no session in the window used it, and it is not a skill with `disable-model-invocation: true`, which only the user starts | a skill is never cut: fix its trigger from the words `prompts` holds for its job, and leave it as it is where no prompt asked for the job. Any other piece: cut it, with its part once nothing of the part is left; an MCP server no part brings has no Handbook path, so its cut is the person's, and one still waiting in its scope's `handbook requests` counts as `keep` until the person approves it. A hook that only runs in silence, such as a cleanup at session start, shows no use: judge it by what it guards. A program the person runs from a terminal, or one run only through a form `use` does not follow, shows no use either: judge it by what it does. A piece of the user scope counts only this workspace's sessions: it is unused only when `use` in each workspace `handbook workspaces` lists finds no use |
| `merge` | another part does the same job | one part keeps the job |
| `keep` | none of the above | none; its step 2 figures stand |

**Hunt for duplicates too, not only gaps, across every rule file, not only the ones you touch.** `uv run "$M" rules` lists the pairs of rule lines that share most of their wording, over `CLAUDE.md` and its imports, `.claude/docs`, the skills, the role cards and memory. Judge each pair. The same rule stated twice for the same reader is a copy: cut every copy but the owner's per the `writing` skill's `references/rules-for-agents.md`, fixing any copy that has drifted into a contradiction. These stay: an index row beside its page, a skill's summary of its own reference, a role card repeating a rule for a subagent that never loads the source, and a doc for a person beside the skill for the agent. Each copy is a row in step 4.

**Name the dead rules too**: a rule that repeats what Claude Code or the model already does, and a rule a later rule or a hook replaced. Read each line of every rule copy Handbook wrote, `.claude/rules/handbook/**` and `~/.claude/rules/handbook/**`, and the workspace `CLAUDE.md` against the system prompt and tool descriptions this session holds, which are the running version's own, and against the defaults the Claude Code docs state. A rule that restates one is a candidate; a rule that contradicts one is a finding for the user, who rules which holds. Each is a row, and a candidate is cut only after step 6 proves the behaviour holds without it.

**Stale paths, stale commands, rule files that contradict each other, memory included, and wording written for older models are what step 1's `/doctor prompt-audit` finds.** Each finding is a row: verify it at its source, and a hunk that rewrites a skill description goes to the user, since step 5 keeps the user's trigger phrases.

**Read every outside practice you rank high at its source yourself.** A research subagent's figure is a lead, not a fact; WebFetch reads 100,000 characters per call, so pass `offset` for the rest of a long page. Where our measurement disagrees with vendor advice, ours wins for our setup and the row says so; where a source disagrees with a rule here, the user rules.

## 4. Bring the cut

**The detail goes in the item's `audit.md`**. It opens with the last line of `use`, the pieces and lines of the parts on in both scopes, beside the last audit's, so the size of the setup is a figure every run moves, then the count of `use` rows per verdict, the parts' rows and the MCP rows apart, each adding up to its own figure in that last line. Then one row per transcript candidate, per part whose verdict is not `keep`, per note of `use`, and per outside practice:

| Candidate | Evidence | Our setup | Change and cost | Owner file | Left out and why |
| --- | --- | --- | --- | --- | --- |
| the ask, correction, decision, ban hit, practice or `use` note | sessions with a quoted prompt or hit sample; or the source with its date and its mark, measurement or opinion | `path:line`, and the verdict: follows, breaks or missing | new skill, edit, gate, merge or cut, and what it costs | the file the change lands in | blank, or the reason it is not done |

**The chat gets one short table instead**, so the user can choose at a glance. One row per change, the picks first in rank order, then the rows left out. A part replaced by a built-in or cut ranks above an edit, and an edit above an addition: the smaller setup wins. Each cell is a plain phrase; quotes, `path:line` and source links stay in `audit.md`.

| # | Change | Why | Cost | Call |
| --- | --- | --- | --- | --- |
| 1 | what changes for the agent or the user, one line | `4 sessions` or the source name with its mark | what it adds or risks | `pick` |
| 2 | … | … | … | `leave` — the reason, such as already covered at a named skill |

Then `AskUserQuestion`, multi-select, one option per `pick` row named by its number and change; the tool takes at most 4 options per question, so group the picks by owner file across questions. The user can pull a `leave` row back in through "Other". Change nothing before the answer. A row whose check turns up a new cost while you apply it goes back to the user first.

## 5. Write it

- **Place each rule** with the "Where a new rule goes" test in `~/.handbook/parts/harness/rules/harness.md`.
- **Only what the model would not do on its own.** Keep workspace facts, ids, gotchas that cost a session, and the user's decisions. Cut generic advice, restated `CLAUDE.md` rules, narration of what a script already does, and the story behind a rule — it keeps at most one short reason clause, per the `writing` skill's `references/rules-for-agents.md`.
- **Trigger phrases in the description**, taken from the user's own words in the prompts. Write the description as a quoted YAML string or a `>-` folded block; a bare `#` or `: ` in it can cut it short. Run `python3.14 ~/.handbook/parts/harness/hooks/skill-lint.py --all <the part's skills folder>` after editing.
- **Write through Handbook**, by the table in step 1 of the `harness-change` skill, and an external piece by `handbook --root <ws> adopt <path or settings file#/pointer> --part <part>` once the part is on and applied there, a one-hook group then given the `[[hook]]` edit of step 3, never by a `handbook add` beside it, which would run it twice; an external piece to delete is left to the person, since Handbook has no command that deletes one: an edit in the part's `dir` from `handbook show <part> --json`, a new entry with `handbook add`, a cut of one piece as its entry deleted there, since no Handbook command drops one entry, a merge as the copies and then the cut. Then `handbook check` and `handbook apply` in every scope `handbook workspaces` lists with the part on. A held change's `handbook approve <id>` line goes to the person. A part is cut in this order: `handbook off` in every such scope, `handbook apply` there, the person's `handbook approve` for what Handbook holds, then, after step 6's proof and once no such scope's `handbook requests` holds a change of the part and its `handbook status` shows nothing of it, `handbook remove`. Every other file the cut or a merge takes away stays, owed to the person by the file rule in step 4 of the `harness-change` skill.
- **A ban that keeps being broken gets a gate**, in the part's `hooks/`, added with `handbook add <part> hook <event> <matcher> hooks/<file> --run python3.14 --gate`, the matcher `''` for an event with none, built by the hook rules in `references/rules-for-agents.md` of the `writing` skill. Match only command positions, with heredoc bodies blanked.
- **Test a hook in the part's `hooks/tests/`**, run by the part's one `test` command. `handbook add <part> test` replaces that command, so extend it as `handbook add <part> test '<old command> && sh hooks/tests/<new test>'`; `handbook test <part>` then prints `test <part>: passed` when it exits 0. A hook change is live on the next tool call once `handbook apply` has written it.

## 6. Prove it

Run `handbook check --load` in the workspace: each skill and rule the scope wants is loaded; a hook is proved by `handbook test` and one call it refuses and one it passes. `handbook check --load` runs on haiku, whose smaller window shrinks the skill listing, so read the listing with `listing 1` after the next session on the workspace's own model: the instruction files and the size of the skill listing. Then the live before-and-after runs of every rule added, changed or cut, per `references/rules-for-agents.md` of the `writing` skill. A part replaced by a built-in or cut goes only after the case it was built for passes without it in such a run; a case that fails keeps the part, and the row says so. Then the self-tests, a fresh `reviewer` subagent on the whole diff, the fixes, the commit. `~/.handbook/parts/harness/docs/claude-code/instruction-loading.md` holds the loading facts that bite: the import dialog that defaults to No, hook text summarized at compaction, the skill listing budget.

## 7. Report

**The same chat table, with `Call` replaced by `Outcome`**: `done` with the commit, `dropped by user`, `left out` with its reason, `blocked` with what blocked it, or `held` with the person's `handbook approve <id>` line and the `handbook remove` owed after it; a row that leaves a file delete to the person names the file, with the `handbook --root <ws> on <part> --with-needs` and `handbook --root <ws> apply` lines the person runs after it. Every row from step 4 stays in it, so nothing proposed goes missing. Below the table, only a correction of any figure an earlier reply gave that a stricter check disproved. Commit per the workspace's commit rule.
