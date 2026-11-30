---
name: harness-sync
description: "Keep the wired workspaces' agent setups in step, run from the workspace that should gain — list each skill, `.claude/rules` file, `.claude/docs/` file, memory note and settings key the other wired workspaces hold and this one lacks, with the workspace names each one carries, pick the generic ones, bring the user the list, and move the picks into `../agents` so every wired workspace gets them. Load it when the user says \"harness-sync\", \"sync the setup\", \"what does this workspace have that the others lack\", \"share this skill with the other workspace\" or \"bring the workspaces in step\". Not for learning from transcripts (`/harness-learn`), not for one change the user names (`/harness-change`) and not for wiring a new workspace (`wire.py`)."
argument-hint: "[workspace]"
disable-model-invocation: true
---

# Harness sync

Run it from the workspace that should gain. A wired workspace is a folder under `~/workspace` whose `CLAUDE.md` holds `@../agents/rules.md`; `scripts/harness-sync/scan.py --for <this workspace>` lists what the other wired workspaces hold that this one lacks, and the shared items this one does not link. The generic picks move into `../agents`, so this workspace and every other wired one link them. With a workspace argument, that workspace is the one that gains. The "Where a new rule goes" test in `../agents/rules.md` decides where each item lives. Register the work on the board first.

## 1. Measure

Read each wired workspace's `CLAUDE.md` for the names `scan.py` cannot see in folder names: the folders that hold its repos and local tools, its tracker and project keys, envs, chat channels, cloud and vendor services. Then:

```bash
uv run "$HOME"/workspace/agents/scripts/harness-sync/scan.py --for <this workspace> --repos-in source,<tools folder> --name <workspace>=<KEY>,<env>,<channel> > <item>/evidence/scan-1.tsv
```

One tab-separated line per item: workspace, kind, item, path, the names found in it, the proposed home. A workspace's names are its folder name, the folders under each `--repos-in` folder (default `source`), and the `--name` values. `not wired` rows are shared items a workspace has no link to; `shadows shared` rows are a workspace's own copy of a shared item that neither reads it as a base nor links parts of it; `stale link` rows point into `../agents` at something gone.

## 2. Classify every row by reading it

The names column is a lead, never the verdict. Read each item before you propose its home:

- **A name in a story or an example only** — the rule is shared once the example goes.
- **No name, yet one workspace's job** — a path glob into that workspace's services, a brand, hardware only it has: it stays.
- **Already covered** — grep `../agents/rules.md`, the shared skills and docs for the rule. A covered item is a delete in its workspace, never a second copy.
- **Mixed** — a shared core with workspace lore: it stays, per "When an item fits neither" below.

## 3. The cut is the user's

Write the table to the item's folder with the columns workspace, kind, item, names found, proposed home, why. Every generic row — shared, not wired, shadows shared, stale link, covered — is picked; a row that carries one workspace's lore stays. Show the picked rows as a table in a reply that ends the turn, with the columns item, kind, from, to and why; this reply lists no row that stays or is not picked, and its table bends the no-tables reply rule in `rules.md`. Close the reply with the ask "move all, or drop some". Never call `AskUserQuestion` in that turn: the UI folds the reply text above a question into a one-line summary, so the user sees the question without the list. On a "drop some" that names no rows, ask for the rows to drop as multi-select questions grouped by kind, each option the item, its home and the reason in one line; the tool takes 4 options per question and 4 questions per call, so a longer list takes more calls. Nothing moves before the answer.

**When an item fits neither** shared nor stays, it is not picked: a split drops its lore, adds listing characters and makes a workspace file bend the shared rule.

## 4. Apply the picks

| Kind | Move |
| --- | --- |
| skill, `.claude/docs/` file | copy into `../agents/skills/` or `docs/`, diff the copy against the original, add its name to the matching loop in `wire.py`, then run `wire.py` on every wired workspace — `link` there removes the original before it links |
| `.claude/rules` file, memory note | write the rule in its one owner (`rules.md` or the skill whose job it is) with the `writing` skill's `references/rules-for-agents.md`, then delete the note and its `MEMORY.md` line |
| settings key | set it in the `wire.py` settings block, so every workspace gets it |
| `not wired` | add the name to the loop in `wire.py`, or delete the shared item when no workspace uses it |
| `shadows shared` | diff the copy against the shared one, fold what it adds into the shared one or a delta file that reads it as its base, then link it |
| `stale link` | delete the link |

Strip the workspace's names from what moves, and point its paths at `../agents` per the `writing` skill's `references/rules-for-agents.md`.

## 5. Prove it

- In each wired workspace: `claude -p "Reply with OK." --max-turns 1`, then `uv run "$HOME"/workspace/agents/scripts/harness-learn/mine.py listing 1` from there. Each moved skill is listed with its description, the listing stays under its budget, and `agents/rules.md` is among the instruction files.
- `scan.py` again: every picked row is gone, and no new one appeared.
- `uv run "$HOME"/workspace/agents/scripts/harness-sync/test_scan.py` and the self-tests of every script you touched.
- A fresh `reviewer` subagent on the whole diff, then the fixes.

## 6. Report and commit

The picked-rows table from step 3 again, each row saying what moved and where. Commit `../agents`, and each workspace repo the move changed, per its commit rule.
