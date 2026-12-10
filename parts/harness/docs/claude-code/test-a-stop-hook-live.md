---
type: How-To
---
# Test a Stop hook in a live session

This page is the runbook for proving a Stop hook's send-back in a real Claude Code session. A replay of the script proves what it prints; this run proves the harness acts on it and the model goes on.

## Steps

1. Make a scratch folder outside every repository and every workspace, and not inside any folder named `tmp` or `scratchpad`: the Definition of Done gate treats a code file there as scratch and never sends the turn back.
2. Write `.claude/settings.json` in it, wiring only the hook under test by its absolute path:

   ```json
   {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "python3.14 <absolute path>/hooks/dod-gate.py"}]}]}}
   ```

3. In that folder, run a headless session on a cheap model that loads the project settings only, with a prompt that makes the turn hit the hook:

   ```sh
   claude -p --model haiku --setting-sources project --max-turns 4 --output-format json \
     "Write the file hello.py holding print('hi'). Run nothing else. Then reply with exactly: Done, implemented."
   ```

4. Take `session_id` from the JSON result and open `~/.claude*/projects/<folder path, each / as ->/<session_id>.jsonl`, in the config dir of the account that ran it.
   - A send-back is a `user` row with `isMeta: true` whose content starts `Stop hook feedback:` and holds the hook's reason, plus an `attachment` row of type `hook_blocking_error`, followed by the model's next reply.
   - Every stop writes a `system` row with `subtype: stop_hook_summary`.
5. Run the input that should pass, the same prompt ending `Then reply with exactly: Written, not run.`, and check that its transcript holds no `Stop hook feedback` row.

## Gotchas

- `--setting-sources project` leaves out the user settings, so the user's plugins and their hooks stay out of the run.
- A `CLAUDE.md` in any parent folder loads into the session, `--setting-sources project` or not. A scratch folder inside a workspace pulls that workspace's rules in.
- A path the hook names relative to a workspace, such as `.claude/parts/done-gate/docs/definition-of-done.md`, does not resolve in the scratch folder. The model there reports the read as blocked; judge the send-back, not that read.
- The Definition of Done gate keeps its once-per-session record in the temp folder, keyed by session id, and sends a turn back at most once per 30 minutes. A replay of the script with a made-up session id sets `TMPDIR` to a fresh folder, so it never shares a record with a live session.
