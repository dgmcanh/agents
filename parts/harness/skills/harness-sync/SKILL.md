---
name: harness-sync
description: "Keep the workspaces' agent setups in step, run from the workspace that should gain — list each part the other workspaces have on and this one lacks, and each stray skill, rule, doc, settings key and memory note no part brings, with the workspace names each one carries, pick the generic ones, bring the user the list, and move the picks into a shared part with Handbook so every workspace can turn it on. Load it when the user says \"harness-sync\", \"sync the setup\", \"what does this workspace have that the others lack\", \"share this skill with the other workspace\" or \"bring the workspaces in step\". Not for learning from transcripts (`/harness-learn`), not for one change the user names (`/harness-change`) and not for setting up a new workspace (`handbook apply` in it)."
argument-hint: "[workspace]"
disable-model-invocation: true
---

# Harness sync

Run it from the workspace that should gain. The workspaces are the entries of `handbook workspaces` with `scope: "workspace"`, the ones a `handbook on` or `handbook off` registered; its `user` entry is the user scope, read with `handbook --user`, never with `--root ~`. A generic pick moves into a part of the `agents` source, so this workspace and every other one can turn it on. With a workspace argument, that workspace is the one that gains. The "Where a new rule goes" test in `.claude/parts/harness/rules/harness.md` decides where each item lives. Register the work on the board first.

## 1. Measure

Read each workspace's own `CLAUDE.md` for its names: the folders that hold its repos and local tools, its tracker and project keys, envs, chat channels, cloud and vendor services. Then save each output in the item's `evidence/`:

```bash
handbook workspaces --json > <item>/evidence/workspaces.json            # each workspace and its status
handbook --root <workspace> list --json > <item>/evidence/list-<workspace>.json       # once per workspace: its parts, on or off
handbook --root <workspace> status --json > <item>/evidence/status-<workspace>.json   # once per workspace
handbook --root <workspace> find '<name>'                               # each name, to see which parts carry it
```

Then read each workspace's memory folder, `~/.claude*/projects/<its root's path with / and . as ->/memory/*.md`, for the notes that state a rule.

The rows come from these, one per item:

- **on elsewhere**: a part another workspace has on and this one has off.
- **stray**: a skill, a `.claude/rules` file, a `.claude/docs` file or a settings entry in a workspace that no part brings, as `handbook status` lists it.
- **hand edit**: a target Handbook wrote that someone changed in place, as `handbook status` lists it.
- **memory**: a note in a workspace's memory folder that states a rule.

## 2. Classify every row by reading it

The workspace names in an item are a lead, never the verdict. Read each item before you propose its home:

- **A name in a story or an example only** — the rule is shared once the example goes.
- **No name, yet one workspace's job** — a path glob into that workspace's services, a brand, hardware only it has: it stays in that workspace's own source.
- **A generic part in another workspace's own source** — the whole part moves into the `agents` source with each part it needs from the same source, since a part needs others by name among its scope's sources; a needed part that carries that workspace's lore keeps the row where it is. Each workspace that had it on turns the moved part on.
- **Already covered** — `handbook find` the rule's words. A covered item is a delete in its workspace, never a second copy; a covered stray's delete is left to the person, since Handbook has no command that deletes a stray.
- **Mixed** — a shared core with workspace lore: it stays, per "When an item fits neither" below.
- **Left to the person** — what Handbook refuses or the edit gate keeps from an agent: a stray hook whose type is not `command`, which stays in its workspace's own settings or is the person's to delete; a hook the stray-hook row in step 4 hands over for a wrapper script; a group of several hooks, since Handbook adopts a group of one hook only and an agent never splits one, so the person splits it and the next harness-sync picks its one-hook groups; a one-hook group with a key Handbook cannot write back (on the group, any but `matcher` and `hooks`; on the hook, any but `type`, `command` and `timeout`), read in the settings file before any pick; a stray whose adopt Handbook keeps for the person, such as a grant; the delete of any stray, though not the link a move replaces; and the script of any hook group left here, which stays with its group. None is a picked row: step 3's reply gives each one line naming it and its file, step 4 does none of it, step 5 checks only what moved, and step 6 lists each again as left for the person.

## 3. The cut is the user's

Write the table to the item's folder with the columns workspace, kind, item, names found, proposed home, why. Every generic row is picked; a row that carries one workspace's lore stays. Show the picked rows as a table in a reply that ends the turn, with the columns item, kind, from, to and why; this reply lists no row that stays or is not picked, apart from one line for each thing step 2 leaves to the person, naming it and its file, and its table bends the no-tables reply rule in `.claude/parts/writing/rules/writing.md`. Close the reply with the ask "move all, or drop some". Never call `AskUserQuestion` in that turn: the UI folds the reply text above a question into a one-line summary, so the user sees the question without the list. On a "drop some" that names no rows, ask for the rows to drop as multi-select questions grouped by kind, each option the item, its home and the reason in one line; the tool takes 4 options per question and 4 questions per call, so a longer list takes more calls. Nothing moves before the answer.

**When an item fits neither** shared nor stays, it is not picked: a split drops its lore, adds listing characters and makes a workspace file bend the shared rule.

## 4. Apply the picks

| Kind | Move |
| --- | --- |
| on elsewhere | `handbook on <part> --with-needs` here, then `handbook apply`. A part of another workspace's own source moves into the `agents` source first, with the parts it needs from there: each folder copied and the copies committed, as the last row of this step, since Handbook refuses a part name that more than one source of a workspace holds and leaves that part out of every apply and adopt there, with each part that needs it. Then turn it on and apply here, unless this workspace's own sources also hold the old copy, where that waits for the person. The person deletes the old folders and commits, then runs `handbook --root <ws> on <part> --with-needs` where it waited and `handbook --root <ws> apply` in each workspace whose sources held each copy, and approves what it holds |
| stray | into the `agents` part whose job it is, or one made with `handbook new <part> --source agents`; in the stray's workspace, `handbook --root <ws> on <part>` and `handbook --root <ws> apply` first, since Handbook adopts only into a part on and applied there, then `handbook --root <ws> adopt <path or settings file#/pointer> --part <part>`, for any stray but a hook group; then `handbook on <part>` and `handbook apply` in each other workspace that should have it |
| stray hook | the group and its script move together. Handbook writes a hook as `<run> "<script>"`, and a part's `[[hook]]` carries only a command, so a hook whose type is not `command` stays in its workspace's own settings, and one whose command runs no file of its own, or which has a shell operator (`&&`, `||`, `;`, `|`) before its file or any word after it, is the person's pick of a wrapper script and is not adopted. Handbook adopts a group of one hook only; a group of several is left to the person, per step 2. Pick the target part: one on in no other workspace yet, or a new one from `handbook new` when the part whose job it is is on elsewhere, since an apply there before the edit below would write a hook naming a script it lacks. Turn it on there and apply it, `handbook --root <ws> on <part>` and `handbook --root <ws> apply`, since Handbook adopts only into a part on and applied. Copy the script into `hooks/` of the part's `dir` from `handbook show <part> --json`, leaving the old one in place, since the adopted hook keeps running the old command until the next apply; then `handbook --root <ws> adopt <settings file>#/hooks/<event>/<i> --part <part>`, with `<i>` taken right before each adopt from the pointers `handbook --root <ws> status --json` lists, reading the settings file at each and matching the event, matcher and command, since an earlier adopt shifts it; adopt moves the group into the part's manifest as a `[[hook]]` running the old command. Edit that `[[hook]]`, in `part.toml` of the same `dir`, to `script = "hooks/<file>"` and `run` the command's own words before the file (none for an executable run bare), with `gate = true` when the hook refuses calls, since Handbook keeps a gate's removal for the person and writes it fail-closed only with that flag; then `handbook check` and `handbook --root <ws> apply` there, and the old script's delete is owed to the person, by the file rule in step 4 of the `harness-change` skill. Then `handbook on <part>` and `handbook apply` in each other workspace that should have it. A `.claude/hooks/<file>` stray moves this way with its group |
| linked stray | Handbook adopts no link. A link whose target exists: a target inside a part's folder is that part's and never copied. Where that part is off, the link's delete is owed to the person, with that workspace's `handbook --root <ws> on <part> --with-needs` and `handbook --root <ws> apply` after it, since apply leaves a link that differs from its own in place and exits 1, and a part on and not applied fails the load check; where that workspace's sources lack the part, the part is first an "on elsewhere" row for it, whose `on` and `apply` there wait for the same delete. A part of `scope = "user"` turns on at the user scope only: its link's delete is owed with `handbook --user on <part> --with-needs` and `handbook --user apply` where it is off there, and nothing is turned on in the workspace. Any other target: copy it into the part, its old copy's delete owed to the person by that file rule, add it with the `handbook add` surface of its kind (`skill skills/<name>`, `docs docs/<file>`, `rule rules/<file>`, `agent agents/<file>`), delete the link, then `handbook --root <ws> on <part>` and `handbook --root <ws> apply`, and the same in each other workspace whose own link pointed at the moved target. A link whose target is gone: its delete is owed to the person, per step 2, with that workspace's `handbook --root <ws> on <part> --with-needs` and `handbook --root <ws> apply` after it, for the part that now brings its job, since apply leaves the dangling link in place and exits 1 |
| hand edit | `handbook --root <ws> adopt <target> --part <part>` to keep the edit, or `handbook --root <ws> apply --discard <target>` to drop it |
| memory | write the rule in its part's `rules/<part>.md` with the `writing` skill's `references/rules-for-agents.md`, adding it with `handbook add <part> rule rules/<part>.md` when the part has no rule yet, then `handbook --root <ws> apply` in every workspace `handbook workspaces` lists with the part on, since Handbook copies a rule, then delete the note and its `MEMORY.md` line |

A doc that moves into a part, or whose link step 4 owes the person, leaves `.claude/docs/<file>`, and Handbook links no doc back: repoint every line that cites the old path, found with `handbook find '.claude/docs/<file>'` in each scope and `rg` over each workspace's own `CLAUDE.md` and `docs/`, at `.claude/parts/<part>/docs/<file>`. Strip the workspace's names from what moves into the `agents` source, and point its paths at `.claude/parts/<part>/` per the `writing` skill's `references/rules-for-agents.md`. A change Handbook holds for the person is the person's `handbook approve <id>`: hand them that line. An adopt Handbook refuses because it is the person's, naming a person-only kind, is handed to them as the `handbook adopt …` line; any other refusal names what to fix first.

## 5. Prove it

- In each workspace that changed: `handbook check --load`, where each moved skill and rule is loaded, then, since that check runs on haiku, whose smaller window shrinks the skill listing, `uv run .claude/parts/harness/scripts/harness-learn/mine.py listing 1` after the next session on the workspace's own model: each moved skill keeps its description, and the listing stays inside its budget.
- `handbook status` in each workspace again: every picked row is gone, and no new one appeared, compared by the hook and never by its `#/hooks/<event>/<i>` pointer, which shifts once a group moves; a file or link whose delete step 4 owes the person stays listed and is no failure, and so does a copied part named as in more than one source, by `handbook check` or by a `left out` row of `handbook status`, until the person's delete.
- `handbook test` for each part you touched; it prints `test <part>: passed` when the part's one `test` command exits 0, or `has no test` for a part without one, so first check that command reaches every test file the part holds. Then, for each moved hook, one call it refuses and one it passes.
- A fresh `reviewer` subagent on the whole diff, then the fixes.

## 6. Report and commit

The picked-rows table from step 3 again, each row saying what moved and where, then one line for each thing step 2 left to the person, each held change's `handbook approve <id>` line, and each delete step 4 owes the person, with the `handbook on` and `handbook apply` lines step 4 hands with it, `--root <ws>` or `--user`. Commit each source the move changed, per its commit rule.
