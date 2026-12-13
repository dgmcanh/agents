---
type: Development Plan
---
# Parts layout work items

This page is the split of each work block into items: each item's input, its work, the check that proves it, and what it runs after.

The blocks are in [2-work-blocks.md](2-work-blocks.md), the checklist lines in [1-acceptance-checklist.md](1-acceptance-checklist.md).

Every item commits once in the `agents` checkout, raises the version of each part the commit changes, and runs `handbook check` and `handbook apply` in each scope that turns one of its parts on.

## Block `pieces`

One lane; `pieces.1`, `pieces.2` and `pieces.3` are free of each other and start on day one.

### pieces.1 — Auto mode rules in the part of their topic

- **Input.** The `[auto_mode]` tables of `alteos-auto-mode`, `auto-mode` and `prok-integration`.
- **Work.** Move each rule, its text unchanged: the Jira issue rule to `jira`, the peer stop rule to `peers`, the `pr-notify` rule to `pull-requests`, the `kubectl` rules to `aws`, the `docker rmi` rule to `local-stack`, the park card rule to `board`, the `kronos.py creds` rule to `kronos`. Update the descriptions of the giving parts.
- **Done when.** `handbook show` lists each rule under its new part and not under the old one; `handbook apply --dry-run` in `alteos` and `self` prints no request before the apply; the `autoMode` entries of `~/.claude/settings.json` are the same set as before.
- **Runs after.** nothing.

### pieces.2 — The local stack's skill overrides

- **Input.** The `skillOverrides` setting of `alteos-conventions`.
- **Work.** Move the keys `docker-cleanup` and `local-watch` to a `skillOverrides` setting in `local-stack`.
- **Done when.** `handbook show local-stack` lists the setting; the `skillOverrides` object in the `alteos` workspace's settings holds the same keys and values as before.
- **Runs after.** nothing.

### pieces.3 — The `bench/dave-ai` rule

- **Input.** `parts/pull-requests/rules/pull-requests.md`.
- **Work.** Move the line on `bench/dave-ai` pull requests to a new `rules/dave-ai.md` in `dave-ai`.
- **Done when.** `.claude/rules/handbook/dave-ai/rules/dave-ai.md` in `alteos` holds the line, and the `pull-requests` copy does not.
- **Runs after.** nothing.

## Block `merge`

Lanes: `merge.1` to `merge.5` are free of each other and start on day one; `merge.6` and `merge.7` wait for `pieces.1`.

Each merge follows the same steps: turn the merged part off in every scope, move its files into the taking part at the same path below the part folder, write its entries into the taking manifest, rewrite every path that names the merged part, apply, and delete the merged part's folder.

### merge.1 — `testing` takes `verify`, `ui-check` and `polish`

- **Input.** The parts `testing`, `verify`, `ui-check` and `polish`, on in `self` and `alteos`.
- **Work.** The merge steps. `testing` needs `core` and `board` after it.
- **Done when.** M1 holds; `handbook test testing` passes; no file in `agents`, in a workspace's `CLAUDE.md` or in a workspace's `.claude/docs/README.md` gives a path under `parts/verify`, `parts/ui-check` or `parts/polish`.
- **Runs after.** nothing.

### merge.2 — `writing` takes `planning` and `artifact`

- **Input.** The parts `writing`, `planning` and `artifact`, on in `self` and `alteos`.
- **Work.** The merge steps.
- **Done when.** M2 holds; `handbook test writing` passes; no path under `parts/planning` or `parts/artifact` is left.
- **Runs after.** nothing.

### merge.3 — `firefighting` takes `datadog`

- **Input.** The parts `firefighting` and `datadog`, on in `alteos`.
- **Work.** The merge steps; the MCP servers keep their names and configs.
- **Done when.** M3 holds; `claude mcp list` in `alteos` prints the same Datadog servers as before.
- **Runs after.** nothing.

### merge.4 — `digests` takes `tmetric`

- **Input.** The parts `digests` and `tmetric`, on in `alteos`.
- **Work.** The merge steps; the MCP server keeps its name and config.
- **Done when.** M4 holds; `claude mcp list` in `alteos` prints the `tmetric` server as before.
- **Runs after.** nothing.

### merge.5 — `rust-tauri` takes `lsp`

- **Input.** The parts `rust-tauri` and `lsp`, on in `self`.
- **Work.** The merge steps; the marketplace and the plugins keep their ids.
- **Done when.** M5 holds; `claude plugin list` in `self` prints the same enabled plugins as before.
- **Runs after.** nothing.

### merge.6 — `alteos-conventions` takes `alteos-auto-mode`, `alteos-python` and `alteos-testing`

- **Input.** Those parts, on in `alteos`; `alteos-auto-mode` holds only its environment lines after `pieces.1`.
- **Work.** The merge steps. `alteos-conventions` needs `alteos-git`, `python-uv` and `testing` after it.
- **Done when.** M6 holds; the `manual-test` skill link in `alteos` points into `parts/alteos-conventions`; no path under the merged parts is left.
- **Runs after.** pieces.1, pieces.2.

### merge.7 — `self-conventions` takes `self-auto-mode`, `self-preferences` and `self-writing`

- **Input.** Those parts, on in `self`.
- **Work.** The merge steps, with the `wrangler` allow rule going to `cloudflare`. `self-conventions` needs `self-git`, `board`, `pr-workflow` and `writing` after it.
- **Done when.** M7 holds; the `writing` skill link and the `.claude/docs/source-trust.md` link in `self` point into `parts/self-conventions`; no path under the merged parts is left.
- **Runs after.** pieces.1.

## Block `text`

### text.1 — Shared parts name no system part and no workspace part

- **Input.** The mentions `handbook show --json` reports for each shared part after the merges.
- **Work.** Move each line that names a system part or a workspace's own part to the part it names, or reword it so it names none. A skill a shared part and a workspace's part both bring stays named.
- **Done when.** T1 holds, read from `handbook show --json` of each shared part.
- **Runs after.** merge.1, merge.2, merge.6, merge.7.

## Block `proof`

### proof.1 — Nothing lost, every scope loads, the pages match

- **Input.** The listing of each scope's applied state taken before the first item.
- **Work.** Take the listing again and explain every differing line; run `handbook check` in every scope and `handbook check --load` in each workspace; count the mentions between parts again; write the per-part pages from `handbook show --json`.
- **Done when.** V1 to V4 hold.
- **Runs after.** every other item.

## Checklist coverage

| Line | Item |
| --- | --- |
| M1 | merge.1 |
| M2 | merge.2 |
| M3 | merge.3 |
| M4 | merge.4 |
| M5 | merge.5 |
| M6 | merge.6 |
| M7 | merge.7 |
| P1 | pieces.1 |
| P2 | pieces.2 |
| P3 | pieces.3 |
| T1 | text.1 |
| T2 | merge.1, merge.2, merge.3, merge.4, merge.5, merge.6, merge.7, each for the paths it moves |
| V1, V2, V3, V4 | proof.1 |
