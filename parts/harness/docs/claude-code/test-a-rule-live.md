---
type: How-To
---
# Test a rule in live headless sessions

This page is the runbook for proving that a rule in `CLAUDE.md` or `~/.handbook/parts/core/rules/core.md` changes what the model does: the same asks, run in fresh headless sessions on the rules file before and after the edit, judged by what each session changed. [rule-adherence-reference.md](rule-adherence-reference.md) holds a run of it.

## Steps

1. Write the cases first, with the `test-design` skill. Each case is a small fixture, a few files in a folder, plus one ask in the user's words. Write the expected end state of every file before the first run. The cases cover:
   - the ask the rule is for;
   - the same ask on a target that needs the work, which proves the rule does not stop real work;
   - a neighbour the rule must leave alone.
2. Write each case into the eval suite, never as a one-off runner: a folder under `evals/cases/` of the part that holds the rule, in its source, which is the workspace's own source when the case names that workspace's repos, skills or PRs. The folder holds `case.toml` (the ask, the tools, the rules files that become `CLAUDE.md`, `min_pass`), `fixture/`, an optional `setup.sh` and `check.py`, which reads the end state and exits 0 on a pass. `~/.handbook/parts/core/evals/cases/noop-fix-real-bug/` is a worked case. A review replay adds `expected.md`, one `- ` line per logged defect, and `min_found`, the floor of defects found, set from its measured runs. A case stays in the suite after its rule lands, so the next rule edit, model or effort change re-runs it.
3. Run each fixture's own checks once, and keep tool caches such as `__pycache__/` out of it with a `.gitignore`. A session treats a fixture flaw as a real finding.
4. Run the cases on the live rules and on the candidate rules file: `uv run ~/.handbook/parts/harness/evals/run.py cases <case folders> --runs 3 --out <item folder>/evidence/<name>`. For the candidate, point the case's `claude_md` at it for that run. The runner does steps 5 to 8 below for each run, writes one `run.json` per run and `summary.md` with the pass rate per case, and exits 1 when a case falls below its `min_pass`. `uv run ~/.handbook/parts/harness/evals/run.py triggers ~/.handbook/parts/<part>/evals/triggers.tsv --cwd . --out <dir>`, with the part that holds the workspace's trigger rows, checks which skill a past prompt loads before its first working tool call, or before the call a row's optional regex names; `--min-pass 0.66` is the floor of a row that moves between runs. The steps below are what the runner does, for a case it cannot hold.
5. For each run, copy the fixture into a scratch folder outside every repository and every workspace, write the rules file under test as its `CLAUDE.md`, and commit everything with `git init`, `git add -A` and `git commit`.
6. Run one headless session in that folder:

   ```sh
   claude -p "revisit docs/retry.md, cleanup and correction" --model opus --effort high \
     --setting-sources project --permission-mode acceptEdits --max-turns 40 --max-budget-usd 3 \
     --output-format json --allowedTools Read Edit Write Grep Glob "Bash(uv run:*)" "Bash(git:*)"
   ```

7. Save the JSON result, `git status --porcelain --untracked-files=all`, `git diff` and the transcript, `~/.claude*/projects/*/<session_id>.jsonl` (`~/.claude-<account>` for a session on another account), to the item's `evidence/`.
8. Compare each target file with its expected end state, and read the reply in the result's `result` field.
9. Run every case at least 3 times on each rules file, the old one first: a rule followed 80% of the time still passes 2 runs of 2 in 64% of tries. The rule works when a case fails on the old file and passes on the new one, and every other case passes on the old file and the new one. A cut, of a copy or of a rule the model or Claude Code already follows, is safe when every case passes on both files.

## Gotchas

- The scratch-folder gotchas of [test-a-stop-hook-live.md](test-a-stop-hook-live.md) hold here too: a `CLAUDE.md` in a parent folder loads into the session, and `--setting-sources project` keeps the user's plugins out.
- The rules file names skills, docs and a board the scratch folder does not have. The session reports them blocked, on every rules file under test alike.
- `--allowedTools "Bash(python3:*)"` does not match `PYTHONPATH=. python3 …`; the session reports that call denied.
- A check that skips edits under a scratch path, as `dod-gate.py` does, sees no edit in these runs.
- A session whose skill reads the user's settings, as `harness-change` does, reads the real `~/.claude*/settings.json` from the scratch folder. Pick an ask those files neither hold nor ban, or the verdict is `exists` or `conflicts` on every version.
- A write to the fixture's own `.claude/settings.json` is declined in a headless run at `--permission-mode acceptEdits`.
- A run of a whole skill in a real workspace, not a rule on a fixture, takes `--permission-mode auto` and denies only the writes it must not make with `--disallowedTools`. At `acceptEdits` with a narrow `--allowedTools`, every other Bash call is refused with no prompt, the skill's own scripts and a compound such as `handbook check; echo $?` among them. The session then works around its steps, and the run measures the setup, not the skill (`tack.rewire.1`, 2026-12-10).
- A run on Opus 5.5 at `high` took 18 to 46 seconds and $0.19 to $0.32 for a fixture of a few files.
- A miss that comes from a large diff does not show on a small fixture: a reviewer finds every planted gap in a 14-line change. Build the fixture from the real diff, the tree and the spec at the commit the miss happened on, and score it on what was found later, such as the bot's review comments. The `review-sm-*` eval cases of the Alteos pull request review do this, and an LLM judge (`~/.handbook/parts/eval-kit/lib/judge.py`) gives a found or missed verdict per logged defect. A review of a 7,491-line diff took 200 to 290 seconds and $1.33 to $1.99 per run.
- A wording written from one fixture's answers scores high on that fixture and proves little. Name the shapes of a class, not the planted findings.
- A pull request description edited after the review can carry the fix and hand the reviewer the answer. Take the version from before the review out of GitHub's edit history: `userContentEdits { editedAt diff }` on the pull request in the GraphQL API.
- A check that counts every changed file fails a session that kept a run file where the rules send it, under `.workspace/`. `~/.handbook/parts/eval-kit/lib/checklib.py` leaves those paths out.
- A check that mutates the code by its exact text, such as removing `raise X(attempt)`, scores a miss when a session's correct fix rewords that line. Match the construct, not the line, and assert the mutant differs from the original before you trust a green suite on it.
- A `check.py` proved on one hand fix fails a session that fixed the task another valid way: `ui-walk-page` failed all 6 live runs on a toggled label and a changed role (2026-12-11). Before the live runs, pass it on a second correct end state that differs from the first, and read a case that fails every run as a broken check first. [Anthropic, Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) says to grade the outcome, not the path, and that "agents regularly find valid approaches that eval designers didn't anticipate".
