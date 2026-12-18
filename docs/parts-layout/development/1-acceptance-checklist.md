---
type: Development Plan
---
# Parts layout acceptance checklist

This page is the build checklist for the parts layout: each line is something the rework makes demonstrable, followed by what gets built to demonstrate it.

The layout each line builds against is in [1-layout.md](../technical-specs/1-layout.md).

## Merges

A merged part no longer exists: `handbook list` does not print it in any scope, and no scope turns it on.

- **M1** `handbook show testing` lists the skills `test-design`, `manual-test`, `ui-check`, `polish`, `claim-verify` and `bug-hunt` and the `ui-rules.py` hooks, and the parts `verify`, `ui-check` and `polish` are gone. Built: their files under `parts/testing`, one manifest.
- **M2** `handbook show writing` lists the skills `writing`, `planning-work` and `artifact-write` and the rule `rules/artifact.md`, and the parts `planning` and `artifact` are gone. Built: their files under `parts/writing`, one manifest.
- **M3** `handbook show firefighting` lists the MCP servers `datadog-dev`, `datadog-stage` and `datadog-prod`, and the part `datadog` is gone. Built: the entries in the `firefighting` manifest.
- **M4** `handbook show digests` lists the MCP server `tmetric`, and the part `tmetric` is gone. Built: the entry in the `digests` manifest.
- **M5** `handbook show rust-tauri` lists the marketplace `claude-plugins-official` and the plugins `rust-analyzer-lsp` and `swift-lsp`, and the part `lsp` is gone. Built: the entries in the `rust-tauri` manifest.
- **M6** `handbook show alteos-conventions` lists the Alteos auto mode environment, the `poetry` allow rules, `docs/python` and the Alteos `manual-test` skill, and the parts `alteos-auto-mode`, `alteos-python` and `alteos-testing` are gone. Built: their files under `parts/alteos-conventions`, one manifest.
- **M7** `handbook show self-conventions` lists the self auto mode environment, the self allow rules, the self `writing` skill, its doc rules and the `source-trust.md` file link, `handbook show cloudflare` lists the allow rule for `wrangler`, and the parts `self-auto-mode`, `self-preferences` and `self-writing` are gone. Built: their files under `parts/self-conventions`, the manifests.

## Pieces

A piece that sat in a part named for its surface sits in the part of its topic.

- **P1** Each auto mode rule about a topic is listed by `handbook show` under the part of that topic: the Jira issue rule in `jira`, the peer stop rule in `peers`, the `pr-notify` rule in `pull-requests`, the `kubectl` rules in `aws`, the `docker rmi` rule in `local-stack`, the park card rule in `peers`, the `kronos.py creds` rule in `kronos`. Built: the entries in those manifests.
- **P2** `handbook show local-stack` lists the `skillOverrides` of its own skills `docker-cleanup` and `local-watch`. Built: the entry in the `local-stack` manifest.
- **P3** The rule on `bench/dave-ai` pull requests loads from the `dave-ai` part. Built: `rules/dave-ai.md` in `parts/dave-ai`.

## Text

- **T1** No file of a shared part names a system part or a workspace's own part by its name or its path, except a skill both bring. Built: each such line moved to the part it names, or reworded.
- **T2** Every path under `.claude/parts/` that a part's file, a workspace's `CLAUDE.md` or a workspace's `.claude/docs/README.md` gives resolves to a file. Built: the paths of the merged parts rewritten.

## Proof

- **V1** Every skill, slash command, role card, rule file, hook, permission, env var, settings key, auto mode entry, MCP server, marketplace and plugin a scope had before the rework is there after it. Built: a listing of each scope's applied state before and after, and their difference explained line by line.
- **V2** `handbook check` exits `0` in the user scope and in each workspace, and `handbook check --load` exits `0` in each workspace. Built: the runs.
- **V3** The mentions between parts are counted before and after, from `handbook show --json`. Built: the two counts.
- **V4** The pages [2-shared-parts.md](../technical-specs/2-shared-parts.md), [3-alteos-parts.md](../technical-specs/3-alteos-parts.md) and [4-self-and-user-parts.md](../technical-specs/4-self-and-user-parts.md) list what `handbook show` prints for each part. Built: the pages written from `handbook show --json` after the last move.
