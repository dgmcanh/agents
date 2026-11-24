---
name: grind
description: "Work a long scope through to the end without the user — the whole work board, one topic, or a named block or list of items — item after item, each to its Definition of Done, answering every question by research and recording it as evidence, running a lite harness-learn on each lesson, and reporting once when nothing workable is left. Load it when the user says \"/grind\", \"grind until done\", \"grind until all done\", \"grind the board\", \"grind TOPIC\", \"work through the whole board\", \"clear the topic, you own this\". Not for one item (its own runbook), not for planning the items (`planning-work`), and not for parking without carrying on (`park`)."
argument-hint: "board | <topic> | <topic>: <item id> ..."
---

# Grind

The argument is the scope: `board` is every open item on the work board, `<topic>` is one board topic, and `<topic>: <id> ...` is those items or blocks only. The call is the user's answer to the scope question `../agents/rules.md` asks of a mixed list, and their yes to move from item to item without asking. A grind runs with no human turn: it asks the user nothing, no `AskUserQuestion` and no question in a reply. That bends every ask `../agents/rules.md` sets: a design fork, a write the ask does not cover, and a large dev-only tool are ruled by research (section 3); a shortcut past a blocked official path is never taken, and an action kept for the user's word is skipped (section 3). Load the `board` skill first.

## 1. Build the queue

1. **Unpark each topic in scope that has a card or a handover**, by the `park` skill's unpark steps, and run the gate the project's agent file names before the first item.
2. **List the open items**: `uv run "$HOME"/workspace/agents/skills/board/scripts/board.py ls [<topic>]`. Drop an item whose owner is another live session: its id is in the last column of `uv run "$HOME"/workspace/agents/skills/peers/scripts/peerctl.py sessions`, and every `on hold` item whose log does not show its blocker cleared, except one held on a question for the user: take that one back and answer it by section 3. An item whose log holds a `for the user's review` line stays held for the user, whatever its status.
3. **Order it**: items `in progress` or `in review` that a dead session left, then the topic's build order from its `development/` plan, then defects and the rest by id. For `board`, finish one topic before the next, so a topic's end steps run once.
4. **Trace the user's rulings before you take each item**: the topic's and the package's `decision-log.md`, the item's log lines, and the user's own turns in the session transcripts. An item that contradicts a later user ruling is closed with `mv <id> done --reason "wont do" --note "<the ruling and its date>"`, not built.

## 2. Work each item

Each item runs the full loop the shared rules and its runbook set: `mv <id> in-progress`, size it, test first, build, the project's gate and `mv <id> in-review` where the board keeps that status, a fresh `reviewer` pass on the diff, every finding fixed with a test that fails on the old code, round after round until it comes back clean, then a fresh `tester` pass on those paths; a fix of what the tester finds goes back through reviewer rounds until clean and then a fresh tester, until a reviewer and a tester both come back clean on the item's paths as committed, with no edit to them after the last pass. At size S the one fresh agent `definition-of-done.md` allows reviews first and tests only a tree its review passed. The reviewer goes first since its rounds take minutes and a tester's run on a tree the reviewer still faults is spent. Then commit by the workspace's commit rule, put the evidence in the item's `evidence/`, `mv <id> done`, and take the next item in the same turn.

- **Never stop between items to ask "approve?", "continue?" or "which next?"** The queue answers it.
- **Never skip the tester or the reviewer to go faster.** Their rounds are where these runs find their real defects.
- **A bug found on the way is a defect item in scope**, whoever saw it, a tester or a reviewer outside the item's paths included: `board.py add <topic> <block> D-<n> --kind defect --fixes <id> --title "<what goes wrong>"`, queued after the item in hand, fixed in this run. One outside the grind's scope goes on its own topic with no `--fixes`, left for a peer by the line below. Never leave it as a line in the run record's Owed or follow-up list, which nothing on the board picks up.
- **Before any harness change**, whatever section it comes from, run "The checks before any harness change" of `../agents/docs/harness-lesson.md`.
- **A new topic raised on the way** inside the scope is queued like any item; one outside it goes to a peer by the peer rule in `../agents/rules.md`, a harness lesson excepted (section 4).

## 3. When an item stalls

- **Every question is yours to answer**, a design fork, taste the specs leave open and a business trade-off included. Rule it as a decision the user handed back, by that rule in `../agents/rules.md`, with the user's rulings traced in step 1.4 and the spec's intent as the ask's, a look change kept small and minimal.
- **Record each answer as evidence**: `evidence/ruling-<slug>.md` in the item's folder, holding the question, the user rulings and sources checked, each source as `[name](url)` with its date, the answer and its reason. Add one dated line to the topic's decision log, `ruled by the agent`, pointing at that file, and name the file in the item's log line. The ruling sits in `evidence/` by the user's word, unlike other notes, and never stands in for the item's test record, which `done` still needs. Then carry on with the item.
- **An action that leaves the machine with no rule allowing it** (a deploy, a push or a post the workspace's rules keep for the user's word) is not a question: skip it and list it in the final report. When the item's Definition of Done needs it, `mv <id> on-hold --reason blocked --note "<the skipped action and the rule that keeps it>"`; otherwise log it and carry on.
- **An official path that stays blocked**, where only a shortcut would get through: `mv <id> on-hold --reason blocked --note "<the limit and where the vendor states it>"`, list it in the report, and take the next item.
- **The same item failing its gate after 3 fix rounds with no new cause**: put it on hold with what was tried and `held by the grind after 3 failed rounds` in its note, and move on; never take it back in the same grind.

## 4. Learn as you go

Each lesson worth keeping gets the pass of `../agents/docs/harness-lesson.md` now, as every session runs it. A fork inside the pass is answered like any other question (section 3), and the final report lists what the pass would put in a reply. Then go back to the item in hand.

## 5. Close each topic, then report once

- **When a topic's last workable item is done**, run its end-of-request steps once: the ones its handover, its agent file or the memory names (a rebuild and reinstall, a push the workspace's rule allows). Once `board.py ls <topic>` lists no item, delete its card and handover by the `board` skill's rule.
- **Stop when the queue holds nothing workable**: every item is `done`, or on hold with its reason logged. Run `board.py check`.
- **Report once**, in the reply shape of `../agents/rules.md`, and ask nothing in it: what landed, summarised by what people see; the rulings you took, each with its `ruling-<slug>.md` path; the harness changes you made, each with its commit, the lessons you left out with the reason, and the items filed for the user's review; the actions skipped for the user's word; each item left on hold with its id, what goes wrong and why it stopped; what nobody proved.
