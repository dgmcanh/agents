# agents

The shared Claude Code setup for every workspace under `~/workspace`, cut into parts that Handbook lists, switches on or off and applies. A rule, a skill or a runbook that does not name one workspace lives here once.

## What is in here

| Path | Holds |
| --- | --- |
| `parts/<name>/` | One part: its `part.toml`, naming the skills, rules, docs, agents, hooks and settings it adds and the parts it needs, and the files themselves |
| `parts/claims.toml` | What each part takes beyond its own folder, from the parts map |
| `parts/tools.toml` | Every tool part, with the words that name its tool; a part not listed is a workflow. It also lists the roles a workspace fills with its own part, such as the ticket tracker. `parts/harness/scripts/part-independence.py` checks what each kind may name |

`handbook list` gives every part, and `handbook show <part>` what it adds, its needs and the parts that need it.

## What never comes here

- A permission, a hook or a setting only one workspace uses: it stays in that workspace's `.claude/settings.json`, or in a part of that workspace's own source.
- A workspace's `CLAUDE.md` and its `.claude/docs/README.md`, which route into workspace paths.
- A skill only one workspace uses: `pr-review` and `confluence-write` stay in `alteos`.

## Adding a workspace

From the workspace root:

```sh
handbook --root . source add agents ../agents
handbook on core --with-needs
handbook apply
```

The first command writes `.claude/handbook.toml`, which the others find. `handbook apply` stops at a change it holds for the person, such as a grant, and prints the `handbook approve <id>` line the person runs in their own terminal. Turn on each other part the workspace wants the same way, then `handbook apply` again. `handbook status` lists what is on and not applied, hand edits and external pieces.

## Adding or changing a rule

The test is in `parts/harness/rules/harness.md`, section "Where a new rule goes": a rule that names no single workspace's repo, service, tracker, env or stack belongs here, and nowhere else. A rule that names one belongs in that workspace. Never both.
