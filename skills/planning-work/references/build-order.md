# A build order from work items

The build order answers one question: in which order does the work happen, from the first item to the last. It carries no estimate of any kind — the ban is in the base — and **no phases**.

**There are no phases.** No waves, no tranches, no milestones, no stages, no sprints, no "minimum viable" cut followed by the rest. The work is one sequence from start to end, and the only structure in it is the dependency order and the lanes that can run beside each other. A grouping that gives several items a shared name and a shared exit is a phase whatever it is called — do not write one.

1. **One ordered sequence.** Every item appears exactly once, from the item that starts on day one to the item that closes the build.
2. **The order comes from the items, not from you.** Read the `Runs after` fields and topologically order them. Where two items are free of each other the sequence still lists them in some order; say plainly that the order between them is free.
3. **Name the lanes.** A lane is a chain one person can carry from its first item to its last without waiting on another lane. Say which lanes exist, which item opens each, and what keeps each lane free of the others — a message contract, a document, a mock. This is what lets several people work at once, and it replaces everything a phase table used to say.
4. **Say which items start on day one** — the ones whose `Runs after` is `nothing`. That is what somebody picking the work up reads first.
5. **One table, the whole build**: position, item id, title, lane, runs-after. No grouping rows, no subtotals, no section per group.
6. **One graph, the whole build**: a mermaid `flowchart` following the runs-after edges, with the lanes visible. One chart, not one per group. No gantt, no dates on any axis.
7. **What proves the work is each item's own `Done when`.** The build order never adds a demonstration of its own, and it never restates an item's checks.
8. Close with **what the checklist asks for and no item carries**. Never a "decisions needed" table: the base's law bans an open question, a pointer to one, and any mention of one, in every doc you write. An undecided detail is a plain decision in the doc and a row in the topic's `open-questions.md`, and the doc never says which is which.

**Asked for a date, a duration, a capacity answer or a phase plan**, in any job: say this workspace does not estimate and does not deliver in phases, hand back the sequence, the lanes and the day-one items, and do not invent a figure or a grouping to be helpful.
