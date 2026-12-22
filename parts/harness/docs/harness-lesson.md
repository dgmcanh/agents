---
type: Agent Rulebook
---
# A harness lesson

This page is the pass a session runs on a lesson about how agents work: a skill, a rule, a hook, a script, a role card. Every session runs it itself, a grind included, and asks nothing first; the standing rule in `~/.handbook/parts/harness/rules/harness.md` says when.

## What counts as a lesson

A lesson is what the standing rule in `~/.handbook/parts/harness/rules/harness.md` names, or a fact no doc held.

- **A lesson about the product** goes into the project's docs or agent file in the same pass, by the docs rule in `~/.handbook/parts/core/rules/core.md`.
- **A user's ruling on how a screen behaves** goes into the project's decision log, and into the spec only when it changes the design or a product rule; its general part also goes into the `ui-check` skill's `references/usability.md` in the same pass, with the source in `ui-check-reference.md`'s "Usability" section. A default, a feedback, an action, a structure or a dead-end ruling that would hold on another screen is general; one about this product's own data is not.
- **A user's ruling on how a screen looks** goes into the project's decision log, and when it would hold on another screen, also into the `ui-check` skill's `references/taste.md` in the same pass, with the source in a row of `ui-check-reference.md`'s "What our sessions show" table. A ruling a rendered page can measure also gets a `look()` kind, or a row of an existing kind's fixtures, proved by `mutate.py`.
- **A lesson about how agents work** gets the pass below.

## The checks before any harness change

Run them before any change to a harness file, a project's agent file, a hook, a permission or an approval step, whatever it comes from: a harness lesson, a product lesson, a defect fix.

- **What did the user rule?** In every workspace `handbook workspaces` lists, from that workspace's root: the work board's items and log lines on those words, the decision logs, its memory folder (`~/.claude*/projects/<its root's path with / and . as ->/memory/`), and the user's own turns, from this workspace's root in one Bash call per workspace, since the Bash tool keeps no variable between calls and `harness` may be off in the others: `M=~/.handbook/parts/harness/scripts/harness-learn/mine.py; (cd <root> && uv run "$M" prompts 2000 | rg -i '<words>')`. A change that goes against a ruling is not made: log `not added: against the user's ruling <where it was found>`. A change that follows or extends a ruling may go ahead.
- **Is it a gate?** A change that removes, loosens or bypasses a hook, a permission rule, an approval step or any other gate is never made on a session's own word. File it for the user instead, on its own item: `mv <id> on-hold --reason waiting --note "for the user's review: <the change, why, and the evidence>"`, and go back to the item in hand. A new gate, or a tighter one, takes the normal path. So does the fix of a false hit, where the gate refused a call its own rule does not ban, and it is not a loosening, on a gate that has a test only: the test gains the false hit as a case and still refuses every case it refused before, and the fresh `reviewer` hunts for any other call the old gate refused and the new one passes. A gate with no test, or such a call found, makes it a loosening: revert the gate change uncommitted, and file it for the user.

## The pass

The pass runs in the session that met the lesson, as a `chore` item on the `harness` topic. It bends the rule that hands a new topic to a peer session: no peer takes it, since only this session's transcript holds the miss. First list the topic's items on hold: a held chore item whose note holds the same miss is this lesson's item, so take it instead of adding one; one whose log holds a `for the user's review` line stays held, and the new sighting goes on it as the log line `for the user's review: seen again, <where>`. From the workspace root:

1. **Does it recur?** `rg -l -e '<regex of the miss>' ~/.claude*/projects/<the workspace root's path with / and . as ->/*.jsonl` names every session where it shows, tool output and subagent reports included; `uv run ~/.handbook/parts/harness/scripts/harness-learn/mine.py context '<regex>' 30` shows the user's own corrections of it.
2. **What covers it already?** `handbook find '<words>'`, which reads both scopes, never a search of the part files, then the rest of step 1 of `~/.handbook/parts/harness/skills/harness-change/SKILL.md`: the whole harness, the settings and the memory, ruled by its step 2 verdicts.
3. **Run the checks above.**
4. **What do the sources say?** Send a `researcher` for every lesson, a miss seen once included: Claude Code's docs and changelog and the vendor's measured posts where the lesson rests on how Claude Code or the model behaves, else the vendor docs, measured studies and standards on the practice. Read the source it ranks highest yourself.
5. **Valid** when it recurs, the user corrected it, a source backs it, or it is a defect a run reproduces, step 3 lets it through, its step 2 verdict is `missing`, `partly` or `exists, not followed`, and the model would not do it on its own. Then make the change by steps 3 to 4 of that harness-change file, prove it by its step 5, have a fresh `reviewer` read the diff, fix what it finds, and commit by its step 6. A miss seen once that step 4 found no source for goes `on hold --reason waiting`, with the regex in its note for the next sighting; any other miss is logged `not added: <the reason>` and closed `done --reason "wont do"`.

The pass skips `harness-learn`'s pick question. Beside each change, the reply lists each lesson left out with its reason and each item filed for the user's review. A `conflicts` verdict keeps the existing rule, and the lesson is logged `not added: conflicts with <path:line>`. Then go back to the item in hand.
