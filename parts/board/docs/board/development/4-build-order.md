---
type: Development Plan
---
# SQLite board build order

This page is the order of the SQLite board build from the first work item to the last: the day-one item, the lanes, the full sequence, the graph, and what no item carries.

The items and their `Done when` checks are in [3-work-items.md](3-work-items.md).

## Day one

1.1 The database, the query module and the commands is the only item that starts on day one. Every other item runs after it.

## Lanes

A lane is a chain a single person can carry from its first item to its last. Each lane edits its own files, by the file split in [2-work-blocks.md](2-work-blocks.md).

| Lane | Opens with | Items | Waits on another lane |
| --- | --- | --- | --- |
| Store | 1.1 | 1.1, 1.2 | no |
| Page | 2.1 | 2.1, 2.2 | no, after 1.1 |
| Migration | 3.1 | 3.1, 3.2, 3.3 | 3.2 waits on 1.2 and 4.1; 3.3 waits on 1.2 |
| Consumers | 4.1 | 4.1, 4.2, 4.3 | 4.2 and 4.3 wait on 3.2 and 3.3 |

## Sequence

Items whose `Runs after` are all done can run in any order among themselves; the order between them in this table is free.

| Position | Item | Title | Lane | Runs after |
| --- | --- | --- | --- | --- |
| 1 | 1.1 | The database, the query module and the commands | Store | nothing |
| 2 | 1.2 | `check` and `rm` | Store | 1.1 |
| 3 | 2.1 | The PyScript page, replaced by 2.2 | Page | 1.1 |
| 3a | 2.2 | The page in JavaScript from the embedded rows | Page | 2.1 |
| 4 | 3.1 | The `migrate` command | Migration | 1.1 |
| 5 | 4.1 | Hooks and scripts read the database | Consumers | 1.1 |
| 6 | 3.2 | Migrate the `alteos` board | Migration | 3.1, 1.2, 4.1 |
| 7 | 3.3 | Migrate the `self` board | Migration | 3.1, 1.2 |
| 8 | 4.2 | The shared rules, skills and docs | Consumers | 3.2, 3.3 |
| 9 | 4.3 | The `alteos` and `self` workspace files | Consumers | 3.2, 3.3 |

## Graph

```mermaid
flowchart LR
  subgraph Store
    i11[1.1 database, queries, commands] --> i12[1.2 check and rm]
  end
  subgraph Page
    i21[2.1 PyScript page] --> i22[2.2 JavaScript page]
  end
  subgraph Migration
    i31[3.1 migrate command] --> i32[3.2 migrate alteos]
    i31 --> i33[3.3 migrate self]
  end
  subgraph Consumers
    i41[4.1 hooks and scripts] --> i42[4.2 shared rules, skills, docs]
    i41 --> i43[4.3 alteos and self files]
  end
  i11 --> i21
  i11 --> i31
  i11 --> i41
  i12 --> i32
  i12 --> i33
  i41 --> i32
  i32 --> i42
  i33 --> i42
  i32 --> i43
  i33 --> i43
```

## What the checklist asks for and no item carries

Nothing. Every line of [1-acceptance-checklist.md](1-acceptance-checklist.md) is claimed by an item in [3-work-items.md](3-work-items.md).
