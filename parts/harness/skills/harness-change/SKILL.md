---
name: harness-change
description: "Make one change the user asks for to the agent harness — a rule, a skill, a hook, a permission or settings key, a role card, a doc agents read, a memory note — after checking whether the harness already covers it, and say so with its path when it does. Load it when the user says \"harness-change\", \"change the harness so…\", \"add a rule that…\", \"make agents always…\", \"agents should never…\" or \"add a hook for…\". Not for learning from transcripts or auditing the whole setup (`/harness-learn`), and not for bringing the workspaces in step (`/harness-sync`)."
argument-hint: "<request>"
disable-model-invocation: true
---

# Harness change

The argument is the request, in the user's words. Register it on the board first (the `qboard` skill). The harness is Handbook's parts: every read and write below goes through `handbook`, and this skill keeps the judgment.

## 1. Find every part that already touches it

Search the whole harness, never only the part you expect the rule in. Take the key words of the request and their synonyms, and run from the workspace root:

```bash
handbook find '<word>'                          # every part file and manifest entry of both scopes, as <part> and path:line; again per synonym
handbook show <part>                            # each part found: its surfaces, what it needs, what needs it
handbook status                                 # the external pieces no part brings and the hand edits, in both scopes
```

Then read, for the same words:

- the scope's own `CLAUDE.md`, and the user-level `CLAUDE.md` of your Claude account (the folder that holds your memory folder's `projects/`);
- each external piece and hand edit the `status` calls list: the file at its path, or the value at its settings pointer (`settings.json#/permissions/allow/3`);
- the memory folder your system prompt names, and its `MEMORY.md`;
- this session's system prompt and tool descriptions, which are Claude Code's own defaults.

| Kind | Home, in a part | Write |
| --- | --- | --- |
| Standing rule | `rules/<part>.md` | an edit in the part's folder; a part with no rule yet also `handbook add <part> rule rules/<part>.md` |
| Skill | `skills/<name>/` | `handbook add <part> skill skills/<name>` |
| Hook | `hooks/` | `handbook add <part> hook <event> <matcher> hooks/<file> --run python3.14`, the matcher `''` for an event with none, with `--gate` for one that refuses |
| Permission, env, settings key, `autoMode` entry | the part's manifest | `handbook add <part> permissions\|env\|settings\|auto_mode <kind or key> <value>`, a `settings` value as JSON (`'"opus"'`); `auto_mode` only in a part of `scope = "user"` |
| Runbook or reference doc | `docs/` | `handbook add <part> docs docs/<file>` |
| Subagent role card | `agents/` of the `subagents` part | an edit in its folder; a new card also `handbook add subagents agent agents/<file>` |
| A fact about the user or project | the memory folder | no part |
| The scope's own `CLAUDE.md` | the scope itself | Handbook never writes it; edit it in place |
| The user-level `CLAUDE.md` | each `~/.claude*` folder that holds one | the user's: hand them one bash command that edits every copy and keeps a `.bak` of each |

## 2. Rule on what you found

| Verdict | What it means | Next |
| --- | --- | --- |
| `exists` | a part already does what the request asks | change nothing; reply with its `path:line` and the line that covers it |
| `exists, not followed` | the part says it, and sessions still miss it | a sharper trigger or a gate on that part; go to step 3 |
| `partly` | a part covers some of it | extend that part |
| `missing` | nothing covers it | go to step 3 |
| `conflicts` | the request contradicts a rule, a hook or a Claude Code default | stop and ask the user which one holds, naming both with their `path:line` |

A request that restates what Claude Code or the model already does is `exists`, with the default as its owner.

## 3. Pick the kind and the part

- **The source** is the "Where a new rule goes" test in `.claude/parts/harness/rules/harness.md`: the `agents` source for what every workspace shares, the workspace's own source for the rest.
- **The part** is the one whose job the change is, by `handbook list`. A job no part owns gets one: `handbook new <part> --source <name>`, with `--scope user` for a job of the user scope, then `handbook on <part>` in each scope that wants it.
- **The kind** follows `references/rules-for-agents.md` of the `writing` skill.
- **Ask the user only for a fork with a trade-off they own**: two homes that change who loads the rule, or a gate that would refuse calls they make today. Otherwise the request is the yes.

## 4. Write it

Load the `writing` skill and follow `references/rules-for-agents.md`. Write in the part's source folder, the `dir` that `handbook show <part> --json` prints, never under `.claude/parts`, which is Handbook's output and its edit gate refuses; add each new entry with `handbook add`. Then:

- **`handbook check`** exits 0. It checks the manifest, the needs, the mentions, the collisions and the links.
- **A skill**: `python3.14 .claude/parts/harness/hooks/skill-lint.py --all <the part's skills folder>` exits 0.
- **A hook**: a test beside the others in the part's `hooks/tests/`. The part's one `test` command must run it: `handbook add <part> test` replaces that command, so give it the old one and the new file, `handbook add <part> test '<old command> && sh hooks/tests/<new test>'`. `handbook test <part>` then prints `test <part>: passed`, which means only that the command exited 0.
- **`handbook apply`** in every scope that has the part on; `handbook workspaces` lists them. A change Handbook holds for the person, such as a new permission, or any settings write at the user scope, is the person's `handbook approve <id>`: hand them that line.
- **A file a cut, a merge or a move takes away**, such as a hook's script or a skill's folder, is never deleted or moved away by an agent: a move copies it, and the old file's delete is owed to the person, after any approve its change waits for. Handbook writes each path its own way per scope, and a scope whose apply held a change or left the part out still runs the old file, so an agent cannot prove nothing runs it.
- **A part copied into another source** goes with the parts it needs from the same source, since a part needs others by name among its scope's sources. Its name then sits in more than one source, which Handbook refuses in a scope whose sources hold each copy: `handbook on` and `handbook check` exit 1 and apply leaves the part out. In each such scope, stop after the copy and its commit: the `handbook on`, the check, the apply and step 5 wait for the person's delete, and that check's failure is none until then. A scope whose sources hold only the new copy goes on.
- **A sibling that now says something else**, such as another skill's "Not for" line or a part's `description`: fix it in the same pass.

## 5. Prove it

- `handbook check --load` in the workspace: each new or changed skill and rule is loaded. Then, since that check runs on haiku, whose smaller window shrinks the skill listing, `uv run .claude/parts/harness/scripts/harness-learn/mine.py listing 1` after the next session on the workspace's own model: each changed skill keeps its description, and the listing stays inside its budget.
- A rule you added, changed or cut gets the live before-and-after runs of `.claude/parts/harness/docs/claude-code/test-a-rule-live.md`.
- A hook gets its own test, then one real call that it refuses and one it passes. An edit to a part's hook is live in every session at once, through the `~/.handbook/parts` links, so a gate under edit judges its own reviewer's Bash calls: the review brief puts probe commands in a script file the reviewer runs. A brief for a gate that parses shell sets its bar up front: a finding blocks only when the old code refused a command an agent would plausibly write and the new code lets it through, and a reviewer lists an input built to break the parser apart, since no regex matches bash on every such input. The brief runs every fuzz or generated-input probe under `uv run .claude/parts/harness/scripts/memcap.py 2048 -- <cmd>`: macOS bounds no process's memory, and one exponential input once grew a fuzz to 80 GB.

## 6. Commit and reply

Commit each source you changed by its commit rule. The reply lists each held change's `handbook approve <id>` line and each file delete owed to the person by step 4, a copied part's old folders with their commit, then `handbook --root <ws> on <part> --with-needs` where it waited and `handbook --root <ws> apply` in each workspace whose sources held each copy, and `handbook --user on <part> --with-needs` where it waited at the user scope and `handbook --user apply` when the user scope's sources held each copy. The reply's answer line is the verdict from step 2 with the parts it changed or found, as `path:line`.
