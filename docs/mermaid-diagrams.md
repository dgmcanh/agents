---
type: Reference
---
# Mermaid diagrams

This page is the reference for every Mermaid diagram type: the keyword that starts it, when it is the right type, and where it renders. Source: [mermaid.js.org](https://mermaid.js.org) "Diagram Syntax" (checked 2026-07-27).

## Where each renders

- **GitHub markdown** (PR descriptions, READMEs, issues): core set plus mindmap, timeline, quadrant, requirement, sankey, xychart, block, packet, kanban, architecture. GitHub pins its own Mermaid version, so anything newer than that pin renders as a raw code block.
- **Obsidian** (how `docs/` is read): core set renders; newer beta types depend on the Obsidian version's bundled Mermaid.
- **Claude artifacts**: rendered natively from a ```mermaid fence or a `<pre class="mermaid">` block; tracks a recent Mermaid, so beta types generally work.
- **Beta keywords** (name ends in `-beta`): syntax can change between Mermaid releases.

## The core set

Eight types that render everywhere listed above.

| Diagram | Keyword | Use when | Do not use when |
| --- | --- | --- | --- |
| Flowchart | `flowchart TD` (or legacy `graph TD`) | Any branching process or decision path: a matcher's decision tree, a guard's pass/reject paths, a deploy pipeline. | The subject is a message exchange between services (use sequence) or a lifecycle (use state). |
| Sequence diagram | `sequenceDiagram` | Time-ordered interaction between participants: service-to-service HTTP calls, Kafka publish and consume, a browser-to-BFF-to-service round trip. | There is only one participant, or ordering does not matter. |
| State diagram | `stateDiagram-v2` | A single entity's lifecycle and the transitions between statuses: policy `draft`/`issued`/`withdrawn`, payment order `CREATED`/`EXECUTING`/`COMPLETED`, invoice `DRAFT`/`OPEN`/`PAID`. | The subject is who calls whom (use sequence) rather than what state a record is in. |
| Entity relationship | `erDiagram` | Data model and cardinality between tables: which service owns which table, one-to-many joins, FK layout before a migration. | Only column types are needed — the table DDL says it. |
| Class diagram | `classDiagram` | Type or interface structure and inheritance: a client package's exported types, an abstract strategy plus its implementations. | The modules are functions, not class hierarchies. |
| Gantt | `gantt` | Dated plan with durations and dependencies: a migration cutover schedule, a multi-week rollout. | The plan is a list of unordered tasks (use a table or kanban). |
| Pie chart | `pie` | One share-of-total breakdown with few slices: cohort split, error-class distribution. | More than about six slices, or two sets are being compared (use xychart). |
| Git graph | `gitGraph` | Branch and merge topology: a stacked-PR layout, a release-branch strategy. | Only the branch names matter. |

## Everything else

Ordered as on mermaid.js.org. Beta means the syntax can still change.

| Diagram | Keyword | Use when |
| --- | --- | --- |
| Swimlanes | `swimlane-beta` | A process split by who owns each step, lanes as actor, team, system, or phase. Cross-team handoffs where the "who" matters as much as the "what". Beta, v11.16.0+. |
| User journey | `journey` | A user's steps through a flow with a satisfaction score per step. Product and UX topics. |
| Quadrant chart | `quadrantChart` | Two-axis prioritisation: effort against impact, risk against frequency. Ranking a tech-debt backlog. |
| Requirement diagram | `requirementDiagram` | Formal requirements and what satisfies or verifies them. Compliance or regulated-feature write-ups. |
| C4 | `C4Context` / `C4Container` / `C4Component` / `C4Dynamic` / `C4Deployment` | System architecture at a chosen zoom level: context, container, component. Marked experimental by Mermaid; auto-layout is the weak point — rendered in Chrome on Mermaid 11.16.0 (2026-07-28), an eleven-node `C4Container` came out as long crossing edges with labels printed on top of other boxes, and `UpdateLayoutConfig` only softened it. The same content as a `flowchart TB` was clean. Fits when the C4 notation itself is the point. |
| Mindmap | `mindmap` | Unordered brainstorm around one central idea. |
| Timeline | `timeline` | Dated events on one line: incident timeline, migration history, release chronology. |
| ZenUML | `zenuml` | Alternative sequence-diagram syntax with a different renderer. `sequenceDiagram` is the syntax used across this workspace. |
| Sankey | `sankey-beta` | Flow volumes splitting and merging: how many payments land in matched, ambiguous, and unmatched; funnel drop-off with real counts. |
| XY chart | `xychart-beta` | Numbers over a numeric or categorical axis: a bar or line chart of latency, throughput, or counts before and after a fix. |
| Block diagram | `block-beta` | Fixed-grid box layout with manual control of placement. A system sketch when a flowchart's auto-layout fights the content. |
| Packet | `packet` | Byte or bit layout of a binary or wire format: a fixed-width file or protocol spec. |
| Kanban | `kanban` | Work items across workflow columns. A snapshot of an in-flight workstream. |
| Architecture | `architecture-beta` | Cloud and infra topology: services, databases, queues, and the groups they sit in. An AWS stack or the local Docker stack. **Labels must be plain words**: a hyphen inside `[...]` terminates the title token, so `[payment-reconciliation]` fails to parse with `Expecting token of type 'ARCH_TITLE'` and every line after it cascades. Write `[payment reconciliation]`. It carries no edge labels. |
| Radar | `radar-beta` | Comparing several options across the same handful of scored dimensions. Tech-choice write-ups. |
| Event modeling | `eventmodeling` | Information flow and state change over time in swimlanes: UI, command, event, read model. Kafka-driven flows with the event names on a timeline. |
| Treemap | `treemap-beta` | Nested proportions: bundle size by module, spend by account, rows by table. |
| Venn | `venn-beta` | Overlap between two or three sets: which policies are in both cohorts. |
| Ishikawa (fishbone) | `ishikawa` | Cause categories feeding one problem. Post-incident root-cause write-ups. v11.12.3+. |
| Wardley map | `wardley-beta` | Components positioned by visibility and evolution, for strategy topics. |
| Cynefin | `cynefin-beta` | Sorting problems into clear, complicated, complex, chaotic, confusion. Planning workshops. |
| TreeView | `treeView-beta` | Directory-style hierarchy with folder and file icons. |
