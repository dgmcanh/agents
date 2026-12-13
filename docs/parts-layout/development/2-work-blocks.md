---
type: Development Plan
---
# Parts layout work blocks

This page is the split of the parts layout rework into work blocks: what makes a block independent, each block, the coverage of the acceptance checklist, the seams between blocks, and what is not a block.

The lines each block builds are the ids in [1-acceptance-checklist.md](1-acceptance-checklist.md). The layout is in [1-layout.md](../technical-specs/1-layout.md).

## What makes a block independent

A block is independent when it edits manifests and files no other block edits. Every block reads the parts as `handbook show` prints them and proves itself with `handbook check` and `handbook apply` in the scopes that turn its parts on. There is no infrastructure to build: Handbook, the `agents` dev checkout and the scopes exist.

## Block `pieces`

- **What it builds.** P1, P2 and P3.
- **What it assumes.** The parts as they are today. Each entry it moves keeps its text, so the settings files keep their entries and only the lock's owner changes.
- **How it is proved on its own.** `handbook show` of the giving and the taking part, `handbook apply --dry-run` printing no person-only change, and the applied state of each scope unchanged.
- **Its risk.** An auto mode entry whose text changes by one character is a new entry, which waits for the person.

## Block `merge`

- **What it builds.** M1 to M7, and T2 for the paths each merge moves.
- **What it assumes.** Block `pieces` has landed for M6 and M7, since it empties `alteos-auto-mode` of its topic rules. M1 to M5 assume nothing.
- **How it is proved on its own.** Per merge: `handbook list` in each scope, `handbook show` of the taking part, `handbook check` and `handbook apply`, and a search for the merged part's path that finds nothing.
- **Its risk.** A merged part's folder is gone while a scope still links it. Each merge turns the part off in every scope before its folder moves.

## Block `text`

- **What it builds.** T1.
- **What it assumes.** Block `merge` has landed, so each line is moved once, in the part that holds it at the end.
- **How it is proved on its own.** The mentions `handbook show --json` reports for each shared part, with none naming a system part or a workspace's own part outside a skill both bring.

## Block `proof`

- **What it builds.** V1 to V4.
- **What it assumes.** Every other block has landed.
- **How it is proved on its own.** Its lines are the proof.

## Coverage

Every checklist line is carried by one block.

| Group | Lines | Block |
| --- | --- | --- |
| Merges | M1, M2, M3, M4, M5, M6, M7 | `merge` |
| Pieces | P1, P2, P3 | `pieces` |
| Text | T1 | `text` |
| Text | T2 | `merge` |
| Proof | V1, V2, V3, V4 | `proof` |

## Seams

| Seam | Blocks | What crosses it | How each side works without the other |
| --- | --- | --- | --- |
| The `alteos-auto-mode` manifest | `pieces`, `merge` | The auto mode environment, which `pieces` leaves and M6 moves | `pieces` runs first; M6 moves what is left |
| The `self-preferences` manifest | `merge` only | The `wrangler` allow rule goes to `cloudflare` inside M7 | One item carries both |
| A part's `version` line | every block | One raise per commit that changes the part | Each commit raises it from what `HEAD` holds |

## What is not a block

- **Raising versions.** Every item raises the version of each part its commit changes.
- **Applying.** Every item runs `handbook check` and `handbook apply` in each scope that turns one of its parts on.
- **The `alteos` workspace's own files.** Its `.claude/handbook.toml`, `CLAUDE.md` and `.claude/docs/README.md` change inside the item whose merge they name.
