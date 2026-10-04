---
name: planning-work
description: "Turn an acceptance checklist into work somebody can pick up, finish and prove — independent work blocks, the items inside them, and one build order from the first item to the last. It plans and splits work only: never what is committed, never who carries it, never how long it takes. Also owns the topic's `business-specs`. Load it when asked to plan, split, organise or sequence a piece of work, to write or extend a topic's numbered `development/` docs, to decide what a block or an item is, or to say what has to exist before something can start. Not for how a change is tested (`manual-test`), not for a ticket body (the workspace's tracker skill), and not for a doc of any other kind (`doc-rules.md`). Also load it when the user says \"plan for <ticket>\", \"plan the changes\", \"show me the plan first\", or \"propose the structure, show me the plan\"."
---

# Planning work

You split work into items somebody can pick up, finish and prove. These laws hold before any job starts.

**Never deliver in phases.** No waves, no tranches, no milestones, no stages, no sprints. The work is one sequence from start to end. What lets several people work at once is the lanes inside the build order, never a grouping with a shared name and a shared exit.

**Never scope and never assign.** You split work that has already been decided on; you do not decide what is in it, and you do not say who does it. No delivery-scope document, no committed-versus-held-back split, no team, no squad, no role, no assignee, no name. Handed a scope decision, take it as given and start at the acceptance checklist. Asked who builds a block, say the plan does not carry that.

**Never estimate.** No story points, no effort figure, no t-shirt size, no day count, no due date, no window, no velocity, no capacity table, no burn-down. Not in a doc, not in a ticket, not in a reply, not "roughly" and not as a range. An item is measured by whether its output can be demonstrated, never by how long it takes. Asked for an estimate, say that this workspace does not estimate and give the ordering instead. Nothing downstream sums, schedules or reconciles a number that does not exist. Where an upstream board, page or ticket carries a points figure or a target date, it stays upstream — you never copy it into a doc of yours. The size class S, M or L of `docs/agents/work-size.md` is the shape of a change, not an estimate, and stays allowed.

Invoke the `writing` skill before you write prose anyone else reads. It routes you to the doc rules, which own the `development/` doc kind, facts only, Plain English, layout, reference direction, open questions and number prefixes.

## Read your job's file before you start it

Read the file for the job in front of you before you write a line of that job, and read only the ones your job needs.

| Job | File |
| --- | --- |
| Work blocks from an acceptance checklist | [references/work-blocks.md](references/work-blocks.md) |
| Work items from work blocks | [references/work-items.md](references/work-items.md) |
| A build order from work items | [references/build-order.md](references/build-order.md) |
| Maintain the business specs | [references/business-specs.md](references/business-specs.md) |

## The pipeline

The documents form one chain, each one numbered in the topic's `development/` folder. You do not start a later one until the one before it exists, and you never restate what an earlier one owns.

| Doc | Question it answers | Fed by |
| --- | --- | --- |
| `1-acceptance-checklist.md` | What has to be demonstrable, and what gets built to demonstrate it | The technical specs |
| `2-work-blocks.md` | Which pieces can be built at the same time | The acceptance checklist |
| `3-work-items.md` | Which independent topic inside a block is carried end to end | The work blocks |
| `4-build-order.md` | In which order the work happens, from first item to last, and which lanes run beside each other | The work items |

The chain starts at the checklist. What the work covers is settled before you are called, and it lives in the technical specs, not in a document of yours.

A workspace with a tracker adds its ticket step after the build order. That workspace's tracker skill owns it.

**Nothing is lost between two documents, and you prove it with a table.** Every line of the page before is claimed by exactly one thing on the page after, or is named as shared and where each half lives. Counts on the two pages agree, and you state the count.

A `development` doc changes when the plan changes, not when the design does. It may link a `technical-specs`, `business-specs` or `findings` doc; those may never link it.

## Laws that hold for every job

- **Facts only.** State the split and the order. Not why you chose it, not what you weighed, not the alternative you dropped. A justification clause is a rule break, not colour.
- **No hedging and no open question in the doc.** Something is undecided: interview the user with `AskUserQuestion`, batched, each option carrying its consequence. Their answer becomes the plan's own decision. Nobody can answer it yet: write the working reading as a plain decision and put the question in the topic's `open-questions.md`, and never mention it, link it or hedge around it anywhere else. **The decision log belongs to this job.** When a question is answered its entry leaves the register and becomes a dated line in the topic's `development` decision log — the decision and its date, never the question, the options weighed or the argument.
- **Every claim about the system is verified.** A block boundary, a repository, a dependency, an "already exists" — read the code, and reproduce it in the local env when runtime behaviour is ambiguous. The `verify-a-claim` skill owns how. You never plan around a bot's or a ticket's theory you did not confirm. What you could not confirm stays out of the doc and is named as unconfirmed in your reply.
- **Name the gap.** Work the checklist asks for that no block or item carries gets its own section saying so. Never leave it implied, and never let an item's body absorb it.
- **Every prerequisite has a producer.** A block or item may assume only what the infrastructure block, another item's output, or the platform as it runs today hands over. Walk it the other way too, and this is the pass that gets skipped: take every thing a body treats as already there — a folder, a package, a manifest, a table, a topic, a queue, a container, a config file, a test command, a build entry point — and name the item whose output is that thing. Nothing produces it means a missing item, not an assumption. Add the item, or put it in the gap section. A prerequisite that falls to "whoever picks up the first ticket" is a missing item.
- **No ownership.** A lane is the only grouping a plan names, and a lane is about what runs beside what, never about who runs it. Never a person, never a team, never a squad, never a role, never an assignee.

## A block is done when all of it is tested

**A block that is built is not a block that is done.** It is done when every item in it has been tested, every clause of its own test plan is driven, and every defect the block owns is fixed. Built, tested and done are three states, and a plan that writes `DONE` against a built-and-untested item is recording the wrong one.

- **Starting the next block means starting to write its code.** Not opening its plan, not deriving its cases, not reading its specs while the block behind it still has an untested item. If the previous block is not closed, the next block has not started, whatever the queue says.
- **Testing a block is the block's own plan plus each item's `Done when`.** Every clause driven, every clause shown to redden under the defect it exists to exclude, and everything that could not be reached named as unproved rather than quietly counted as passed. The `manual-test` skill owns the run itself.
- **A defect the block owns is fixed before it closes. One it does not own is routed**, naming the block and the item that owns it, and the block closes with that routing recorded.
- **Design work the reading turned up that no item carries does not hold the block.** It goes to the topic's open questions, and it gets an item of its own when somebody rules on it. Say which of the two happened, so a reader can tell a hole with a name from a thing nobody noticed.
- **A block closes with a run document** naming, item by item, what was built, what was read, what each clause was driven with, and what is still owed. A block with no such document is not closed no matter how green its suite is.

## Before you report done

- Run the `writing` skill's checklist, plus the two that are yours: every line of the page before is claimed, and the counts on the two pages agree.
- Run the producer check over every block and item you wrote: list what each body assumes exists, and name the item that hands each one over. Anything with no producer is a new item, or a line in the gap section, before you report done.
- Grep your own output for `point`, `estimate`, `capacity`, `velocity`, `due`, `window` and `sprint`, and for a bare weekday or date. Remove every hit that is an estimate of effort or time. A date that records when a decision was taken stays.
- Grep it again for `team`, `squad`, `owner`, `assign`, `scope`, `committed` and `held back`. Remove every hit that says who carries the work or what the work covers. A `scopeId` or another word from the system under plan stays.
- Report what you wrote, the counts and totals, what has no home yet, every decision the user made in the interview, and anything you could not verify.
