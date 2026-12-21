---
type: Development Plan
---
# Parts layout decision log

This page is the dated log of decisions about the parts layout.

- **2026-12-14**, by the user: every part on the machine is reworked into parts by topic, such as `jira` and `prok`, each described by the groups of the harness, with a plan first ("scan all of our parts … rework to re-organize the parts, based on topics, for example jira, prok, each part, define with the new part groups, plan and also do the rework").
- **2026-12-14**, by the user: parts are grouped in a structured way, and a part at its best has few or no mentions of other parts ("each part, in it best, have less to none mentions to other parts (indipendent)").
- **2026-12-14**, by the user: the parts merge by job, among the parts that the same scopes turn on, with no gate hook moved. The other choices were a coarser merge that moves gate hooks and undoes the `self-git` and `alteos-git` split of 2026-12-13, and no merge. Measured from `handbook show --json` that day, leaving out `parts/harness/.attic`: 56 parts with 494 mentions between them across 186 pairs of parts, 79 of them at a part the mentioning part needs; merged by job, 42 parts and 136 pairs; the coarser merge, 26 parts and 65 pairs.
- **2026-12-14**, by the coordinating session: these docs go in a topic of their own that commits with the moves. It named `parts/harness/docs/parts-layout`; the next line moves it.
- **2026-12-14**, by the agent: the topic sits at `docs/parts-layout` in the `agents` repository, outside every part. A page inside a part that names parts counts as that part's mentions: the per-part pages added 148 mentions to `harness` when they were written there.
- **2026-12-14**, by the agent: `prok-integration`, `vscode-integration`, `self-git` and `alteos-git` keep their names and stay their own parts, as the user named and split them on 2026-12-13.
- **2026-12-14**, by the agent: `pr-workflow` and `pull-requests` are neither merged nor renamed. `pull-requests` holds a gate hook and needs `jira` and `alteos-git`, which the `self` workspace does not turn on.
- **2026-12-14**, by the agent: `alteos-writing` stays its own part, since it holds a gate hook, while `self-writing`, which holds none, merges into `self-conventions`.
- **2026-12-14**, by the agent: a part that gives away an auto mode `allow` rule, or a skill, raises MAJOR; one that gives away a `soft_deny` rule raises MINOR; one that takes an `allow` rule or another entry raises MINOR; one that takes a `soft_deny` rule or a need raises MAJOR, as `handbook add` does.
- **2026-12-14**, measured: an auto mode rule moved between parts that one scope turns on, its text unchanged, files no request. `handbook apply --dry-run` in `alteos` printed no change for the `kronos.py creds` rule moved from `prok-integration` to `kronos`; only the lock's owner changes.
- **2026-12-14**, by the agent: the Atlassian MCP server stays outside Handbook. Bringing it under a part is a new MCP server in a new scope, which is the person's change.
- **2026-12-14**, by the agent: `pull-requests` and `housekeeping` now need `repos-sync`. Their scripts already ran it by path: `clean-merged.py` imports its `gitops.py`, and `cleanup.sh` runs `repos_sync.py prune`.
- **2026-12-14**, by the agent: line T1 holds for every line except the kinds the build order names: the board's `jira` column, and the cleanup pass that runs a `rust-tauri` script. The other lines were reworded to name the job in place of the Alteos skill: the review rules in the Definition of Done, the reviewer role card, the `bug-hunt` description, the `repos-sync` skill and one evidence page of `harness`.
- **2026-12-14**, measured after the last move: 42 parts; 447 mentions between parts against 494 before, the retired text under `parts/harness/.attic` left out. Most of what is left is a line naming the `manual-test` or the `writing` skill, counted toward the workspace part that brings its own skill of that name.
- **2026-12-14**, by the agent: the allow rule for stopping a peer stays in `peers` with its text unchanged, though the text names the Alteos workspace's path. A changed auto mode entry is the person's change.
- **2026-12-21**, by the user: the pull request parts split into one shared part and one per workspace, named after an open source project's `CONTRIBUTING.md`: `pr-workflow` becomes `contributing`, on at the user scope; `pull-requests` becomes `alteos-contributing`, which replaces the 2026-12-14 ruling that kept its name; and the self workspace's PR rules leave `self-conventions` for a new `self-contributing`. How many PRs a change becomes is each workspace part's.
- **2026-12-21**, by the agent: a user-scope part may name an every-workspace part. `contributing` names `testing`, `done-gate` and `harness`, and `claude-code` already named `peers`; rewording those pointers away would drop the runbook's links to the rules it rests on.

