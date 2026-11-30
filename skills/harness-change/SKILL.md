---
name: harness-change
description: "Make one change the user asks for to the agent harness — a rule, a skill, a hook, a permission or settings key, a role card, a doc agents read, a memory note — after checking whether the harness already covers it, and say so with its path when it does. Load it when the user says \"harness-change\", \"change the harness so…\", \"add a rule that…\", \"make agents always…\", \"agents should never…\" or \"add a hook for…\". Not for learning from transcripts or auditing the whole setup (`/harness-learn`), and not for bringing the wired workspaces in step (`/harness-sync`)."
argument-hint: "<request>"
disable-model-invocation: true
---

# Harness change

The argument is the request, in the user's words. Register it on the board first (the `board` skill).

## 1. Find every part that already touches it

Search the whole harness, never only the file you expect the rule in. Take the key words of the request and their synonyms, and run from the workspace root:

```bash
rg -n -i -e '<word>' -e '<synonym>' CLAUDE.md .claude ../agents --glob '!**/draft*' --glob '!**/*.db' --glob '!**/tests/fixtures/**'
```

Then read, for the same words:

- the `permissions`, `hooks` and `enabledPlugins` blocks of `.claude/settings.json`, `.claude/settings.local.json` and the user-level `settings.json` of your Claude account (the folder that holds your memory folder's `projects/`), and the hooks section of `../agents/wire.py`, which writes the shared keys;
- the user-level `CLAUDE.md` in that same folder;
- the memory folder your system prompt names, and its `MEMORY.md`;
- this session's system prompt and tool descriptions, which are Claude Code's own defaults.

| Part | Shared owner | Workspace owner |
| --- | --- | --- |
| Standing rule | `../agents/rules.md` | `CLAUDE.md`, `.claude/rules/*.md` |
| Skill | `../agents/skills/<name>/` | `.claude/skills/<name>/` |
| Hook | `../agents/hooks/`, wired by `../agents/wire.py` | `.claude/hooks/`, wired in `.claude/settings.json` |
| Permission, env, settings key | the settings block of `../agents/wire.py` | `.claude/settings.json` |
| Runbook or reference doc | `../agents/docs/` | `.claude/docs/` |
| Subagent role card | `../agents/agents/` | none |
| A fact about the user or project | none | the memory folder |
| The user's own settings and `CLAUDE.md` | none | the Claude account folder; read it, and hand a change there to the user as one bash command: it edits the file in each account folder (`~/.claude*`), keeps a `.bak` copy and checks the JSON still parses. Print it in a code block and `pbcopy` it in the same turn, never as text to paste into the file |

## 2. Rule on what you found

| Verdict | What it means | Next |
| --- | --- | --- |
| `exists` | a part already does what the request asks | change nothing; reply with its `path:line` and the line that covers it |
| `exists, not followed` | the part says it, and sessions still miss it | a sharper trigger or a gate on that part; go to step 3 |
| `partly` | a part covers some of it | extend that part, in its owner |
| `missing` | nothing covers it | go to step 3 |
| `conflicts` | the request contradicts a rule, a hook or a Claude Code default | stop and ask the user which one holds, naming both with their `path:line` |

A request that restates what Claude Code or the model already does is `exists`, with the default as its owner.

## 3. Pick the kind and the home

- **The home** is the "Where a new rule goes" test in `../agents/rules.md`. A shared skill also gets its name in the skill loop of `../agents/wire.py` and a row in `../agents/README.md`.
- **The kind** follows `references/rules-for-agents.md` of the `writing` skill.
- **Ask the user only for a fork with a trade-off they own**: two homes that change who loads the rule, or a gate that would refuse calls they make today. Otherwise the request is the yes.

## 4. Write it

Load the `writing` skill and follow `references/rules-for-agents.md`. Then, by kind:

- **Skill**: `uv run "$HOME"/workspace/agents/scripts/harness-learn/mine.py lint <skills folder>` exits 0.
- **A shared skill, hook or settings key**: run `uv run "$HOME"/workspace/agents/wire.py <workspace>` on every wired workspace, since `wire.py` is what links the skill and writes the hook and the key into each workspace's settings.
- **Hook**: a test beside the others in its `tests/` folder, run green, and the wiring in the settings that owns it.
- **A sibling that now says something else**, such as another skill's "Not for" line or a README row: fix it in the same pass.

## 5. Prove it

- Run `claude -p "Reply with OK." --max-turns 1` in the workspace, then `uv run "$HOME"/workspace/agents/scripts/harness-learn/mine.py listing 1`: a new or changed skill shows with its description.
- A rule you added, changed or cut gets the live before-and-after runs of `../agents/docs/claude-code/test-a-rule-live.md`.
- A hook gets its own test, then one real call that it refuses and one it passes.

## 6. Commit and reply

Commit each repo you changed by its commit rule. The reply's answer line is the verdict from step 2 with the parts it changed or found, as `path:line`.
