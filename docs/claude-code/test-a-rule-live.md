---
type: How-To
---
# Test a rule in live headless sessions

This page is the runbook for proving that a rule in `CLAUDE.md` or `../agents/rules.md` changes what the model does: the same asks, run in fresh headless sessions on the rules file before and after the edit, judged by what each session changed. [rule-adherence-reference.md](rule-adherence-reference.md) holds a run of it.

## Steps

1. Write the cases first, with the `test-design` skill. Each case is a small fixture, a few files in a folder, plus one ask in the user's words. Write the expected end state of every file before the first run. The cases cover:
   - the ask the rule is for;
   - the same ask on a target that needs the work, which proves the rule does not stop real work;
   - a neighbour the rule must leave alone.
2. Run each fixture's own checks once, and keep tool caches such as `__pycache__/` out of it with a `.gitignore`. A session treats a fixture flaw as a real finding.
3. For each run, copy the fixture into a scratch folder outside every repository and every workspace, write the rules file under test as its `CLAUDE.md`, and commit everything with `git init`, `git add -A` and `git commit`.
4. Run one headless session in that folder:

   ```sh
   claude -p "revisit docs/retry.md, cleanup and correction" --model opus --effort high \
     --setting-sources project --permission-mode acceptEdits --max-turns 40 --max-budget-usd 3 \
     --output-format json --allowedTools Read Edit Write Grep Glob "Bash(uv run:*)" "Bash(git:*)"
   ```

5. Save the JSON result, `git status --porcelain --untracked-files=all`, `git diff` and the transcript, `~/.claude*/projects/*/<session_id>.jsonl` (`~/.claude-<account>` for a session on another account), to the item's `evidence/`.
6. Compare each target file with its expected end state, and read the reply in the result's `result` field.
7. Run every case at least twice on each rules file, the old one first. The rule works when a case fails on the old file and passes on the new one, and every other case passes on the old file and the new one. A cut, of a copy or of a rule the model or Claude Code already follows, is safe when every case passes on both files.

## Gotchas

- The scratch-folder gotchas of [test-a-stop-hook-live.md](test-a-stop-hook-live.md) hold here too: a `CLAUDE.md` in a parent folder loads into the session, and `--setting-sources project` keeps the user's plugins out.
- The rules file names skills, docs and a board the scratch folder does not have. The session reports them blocked, on every rules file under test alike.
- `--allowedTools "Bash(python3:*)"` does not match `PYTHONPATH=. python3 …`; the session reports that call denied.
- A check that skips edits under a scratch path, as `dod-gate.py` does, sees no edit in these runs.
- A session whose skill reads the user's settings, as `harness-change` does, reads the real `~/.claude*/settings.json` from the scratch folder. Pick an ask those files neither hold nor ban, or the verdict is `exists` or `conflicts` on every version.
- A write to the fixture's own `.claude/settings.json` is declined in a headless run at `--permission-mode acceptEdits`.
- A run on Opus 5.5 at `high` took 18 to 46 seconds and $0.19 to $0.32 for a fixture of a few files.
- A miss that comes from a large diff does not show on a small fixture: a reviewer finds every planted gap in a 14-line change. Build the fixture from the real diff, the tree and the spec at the commit the miss happened on, and score it on what was found later, such as the bot's review comments. A review of a 7,491-line diff took 200 to 290 seconds and $1.33 to $1.99 per run.
- A wording written from one fixture's answers scores high on that fixture and proves little. Name the shapes of a class, not the planted findings.
