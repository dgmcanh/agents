---
type: Development Plan
---
# Parts layout build order

This page is the order of the work items, from the first to the last, with the lanes that run beside each other.

The items are in [3-work-items.md](3-work-items.md).

## Lanes

- **Lane `pieces`** opens with `pieces.1` and feeds `merge.6` and `merge.7`. It edits manifests no day-one merge edits.
- **Lane `merge`** opens with `merge.1`. Its day-one merges each edit their own parts; a shared part's `version` line is the one thing two of them may both raise, each in its own commit.

Day one: `pieces.1`, `pieces.2`, `pieces.3`, `merge.1`, `merge.2`, `merge.3`, `merge.4`, `merge.5`. The order among them is free.

## The order

| Position | Item | Title | Lane | Runs after |
| --- | --- | --- | --- | --- |
| 1 | pieces.1 | Auto mode rules in the part of their topic | `pieces` | nothing |
| 2 | pieces.2 | The local stack's skill overrides | `pieces` | nothing |
| 3 | pieces.3 | The `bench/dave-ai` rule | `pieces` | nothing |
| 4 | merge.1 | `testing` takes `verify`, `ui-check` and `polish` | `merge` | nothing |
| 5 | merge.2 | `writing` takes `planning` and `artifact` | `merge` | nothing |
| 6 | merge.3 | `firefighting` takes `datadog` | `merge` | nothing |
| 7 | merge.4 | `digests` takes `tmetric` | `merge` | nothing |
| 8 | merge.5 | `rust-tauri` takes `lsp` | `merge` | nothing |
| 9 | merge.6 | `alteos-conventions` takes `alteos-auto-mode`, `alteos-python` and `alteos-testing` | `merge` | pieces.1, pieces.2 |
| 10 | merge.7 | `self-conventions` takes `self-auto-mode`, `self-preferences` and `self-writing` | `merge` | pieces.1 |
| 11 | text.1 | Shared parts name no system part and no workspace part | `merge` | merge.1, merge.2, merge.6, merge.7 |
| 12 | proof.1 | Nothing lost, every scope loads, the pages match | `merge` | every other item |

```mermaid
flowchart LR
  subgraph pieces
    p1[pieces.1]
    p2[pieces.2]
    p3[pieces.3]
  end
  subgraph merge
    m1[merge.1]
    m2[merge.2]
    m3[merge.3]
    m4[merge.4]
    m5[merge.5]
    m6[merge.6]
    m7[merge.7]
    t1[text.1]
    v1[proof.1]
  end
  p1 --> m6
  p2 --> m6
  p1 --> m7
  m1 --> t1
  m2 --> t1
  m6 --> t1
  m7 --> t1
  t1 --> v1
  p3 --> v1
  m3 --> v1
  m4 --> v1
  m5 --> v1
```

## What the checklist asks for and no item carries

Nothing: every line of the checklist is carried by an item.

## What the layout names and no item carries

- **Mentions of a skill that a shared part and a workspace's part both bring.** Handbook counts a line naming `manual-test` or `writing` as a mention of every part that brings a skill of that name, so a shared part naming its own skill counts as naming the workspace's part. The count is Handbook's; no item changes it.
- **The Atlassian MCP server.** `jira` and `confluence` call a server that no part brings: it is set at the user scope outside Handbook.
- **The `jira` column of the board.** The `board` part's skill and specs name the board's own column `jira`, and Handbook counts each such line as a mention of the `jira` part. The column keeps its name.
- **The cleanup pass runs a script of `rust-tauri`.** `cleanup.sh` of the `housekeeping` part runs `stale-targets.py` of the `tauri-builds` skill by its path in the source, in every workspace, and its skill names that skill. `housekeeping` cannot need `rust-tauri`, which only `self` turns on and which holds gate hooks. Where that step lives is not decided.
- **The names `pr-workflow` and `pull-requests`.** They are the shared and the Alteos part of one topic. `pull-requests` holds a gate hook, so neither is renamed or merged.
