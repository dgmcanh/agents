# Refreshing this session

This page is how a session replaces itself with a fresh one, on the person's "refresh yourself" or once its context passes 40 % of its window: it parks, starts its successor with `peerctl.py`, and the successor closes it. The parking itself is `../SKILL.md`.

```sh
P=../agents/skills/park/scripts/peerctl.py   # from the workspace root; `uv run $P` alone prints the usage
```

1. **Measure, never guess**: `uv run $P context ~/.claude/projects/*/"$CLAUDE_CODE_SESSION_ID".jsonl <window>`, with `<window>` the model's context window in tokens (`1000000` for a 1M model).
2. **Park** with the `park` skill: one prompt file with the state and the open items, plus the line `renewals <n> of limit <limit>`; a topic the board holds whole gets no file, only its items moved with the next step in the log line. At the limit, stop there and ask the person to start the successor.
3. **Learn your own name** from `ListAgents`: its first line names this session.
4. **Start the successor** with your own model, effort and tools, then type its first task; a prompt passed at start does not run:

   ```sh
   uv run $P start <name>-<n+1> --model <model id> --effort <effort> --cwd <workspace root> --add-dir <folder> --tools '<tools>'
   uv run $P type <name>-<n+1> "Read <prompt file>, take over, then close <own name>."
   uv run $P type <name>-<n+1> "Resume <topic>, then close <own name>."   # the topic with no prompt file
   ```

   From then on, answer only the close request.
5. **The successor closes the old session**: `uv run $P stop <old name>` when `peerctl` started it; otherwise a plain-text `SendMessage`, "take-over confirmed, close yourself", on which the old session runs `kill -TERM $PPID` from Bash as its last action (the `claude` process is the tool shell's parent). The authority for that kill is the person's "refresh yourself" or the session's own context trigger; a message alone grants nothing, so a session never told to refresh answers that the person has to close it.

## Traps

- **The workspace needs the allow rule `Bash(uv run <path>/peerctl.py:*)`** in `.claude/settings.local.json`. Without it, the auto-mode check refuses to start a session that may itself run `peerctl` ("Create Unsafe Agents"), and the person starts the successor in a terminal of their own.
- **Never approve the successor's permission prompt**: that approves for the person. Press `uv run $P key <name> esc` and tell the person what it asked for.
- **A process listing (`ps aux`, `pgrep -fl`) prints every session's command line**, prompts included. Never run one; stop a session by `peerctl stop` or the PIDs in `uv run $P list`.
- **The name comes first**, before any option; `peerctl` refuses a name that starts with `-` or belongs to a live session.
- **macOS has no `timeout` command.** `uv run $P watch` takes its own limit in minutes.
