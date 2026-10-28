---
name: intake
description: "File the issues and requests the user shows, one message at a time, as items on the workspace's work board, and do nothing else with them — no code reading, no repro, no fix. Load it when the user says \"intake\", \"I will show you issues, file them to the board\", or \"just record the work item, don't dig in\". Not for working an item (the `board` skill and the item's own runbook) and not for planning one (`planning-work`)."
argument-hint: "<topic>"
disable-model-invocation: true
---

# Intake

The argument is the board topic the items go on, such as `prok`. Load the `board` skill first; it owns the blocks, the ids and the commands. Until the user ends the session or says to work an item, every message that shows an issue or asks for a feature is one filing: file it, reply, stop.

## Each filing

1. **Pick the kind and the block.** Something that works wrong is a `--kind defect` in the block of the area it breaks (`ui`, `engine`, `cli`). A new behaviour is an `item` in the `epic` block, named by a short kebab-case id (`tree-collapse-expand`).
2. **Take the next free defect id from the whole board.** `ls` sorts ids as text, so `D-99` shows after `D-216`, and an id taken in another block makes `show` fail:

   ```bash
   uv run "$HOME"/workspace/agents/skills/board/scripts/board.py json | uv run python -c "import json,sys,re; print(max(int(m[1]) for i in json.load(sys.stdin) if (m:=re.fullmatch(r'D-(\d+)',i['id']))) + 1)"
   ```
3. **Add it at `backlog`** with `board.py add <topic> <block> <id> [--kind defect] --size S --title "<what is wrong, and what it should do>"`.
4. **Append the log line by hand.** `add` drops `--note` unless `--status` is given. Write what the user showed and said, the expected behaviour, and any rule the user gave that reaches past the screenshot (`in every tree, at every level`):

   `- <yyyy-mm-dd hh:mm> backlog: from user screenshot — <what happens>. Expected: <what should>. Recorded only; not investigated.`
5. **Copy each pasted image into the item's `artifacts/evidence/`.** The image path follows `source:` in the message, in the session scratchpad, which goes with the session. Name it `report.png`, or `report-actual.png` and `report-expected.png` when the user shows what should happen.
6. **Run `board.py view`, then `board.py check`.**

## What an item holds

- **Only what the user showed or said.** No cause, no guessed fix, no source path you went looking for: each is a claim nobody checked, and the session that works the item checks it.
- **No count of the things it names** (`wraps onto a second line`, not `wraps onto two lines`); the workspace's counting hook refuses it.

## The reply

The answer line names the id, the status and the block. Then `**Defect:**` or `**Item:**` with the behaviour in a sentence, `**Screenshots:**` with the saved paths, `**Next number:**` with the next free defect id, and the confidence line.
