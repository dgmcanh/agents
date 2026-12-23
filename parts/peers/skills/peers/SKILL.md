---
name: peers
description: >-
  Start, drive, watch and stop peer Claude Code sessions with peerctl, and find and message any live session on
  this machine, on any account; restart this session on another account. Load it before starting a peer or
  messaging a session, when `ListAgents` misses a named session, and on "start a peer", "message session NAME",
  "list the sessions", "rebirth". Not for parking a topic or a peer build (`peer-build`).
---

# Peers

`peerctl`, a command on the `PATH`, starts and drives peer sessions, each a window of the tmux session `peers` on the tmux server `peerctl`, runs a headless peer with no window, and lists every live session on the machine. `peerctl` alone prints every command. This part's `docs/claude-code/peer-sessions.md` is the person's side: how to watch a peer and type in it.

## A headless run

- **Use `run` for a one-shot job with a file or a report as its output**, such as a review that writes its verdict. Nobody types into it or watches it, and no tab opens. Use `start` when you or the person may need to step in while it works, as in a build.
- **`run` is `claude -p` at `--permission-mode auto --permission-prompts none`.** A call that would prompt is denied, never left waiting. The run goes on without the call, and `run` lists every denial when the run exits. Report the denials to the person and never retry them yourself.
- **Start it with the Bash tool's `run_in_background`, never with `&` or `nohup`**: only a call the harness tracks tells you when it ends. `run` blocks until the process exits, then prints the exit code, the last result and the denials. It exits 1 on a run that failed, was killed or gave no result. A stop sent to `run`, such as `TaskStop`, ends its `claude` too. When `CLAUDE_LAUNCHER` is set, the first line on stderr is the launcher's `claude-account: <account>` line, which names the account the run uses. Pin the account with `--account`, as `start` does.
- **A forked skill such as `/code-review` runs in the foreground under `-p`**, and `claude -p` waits for a background Bash job or agent before it exits. A finished background job starts a turn of its own, so the run can have more than one result, and `run` reports the last one. Brief the run to write its output file only once every job it started has reported.
- **`--log FILE` keeps the whole stream-json transcript**, and `claude --resume <session id>` reopens the session afterwards. `--minutes` caps the run, 90 by default. A run that hits the cap is killed and reported as such.

## Message another session

- **`ListAgents` reads the `sessions/` folder of your config dir**, `~/.claude` or `~/.claude-<account>`. The account launcher links that folder to `~/.claude/sessions` (the launcher part's `docs/claude-code/multi-account.md`), so every account's sessions show there and `SendMessage` takes the bare name.
- **When a session the user names is missing from `ListAgents`**, its account folder is not linked yet. `peerctl sessions` lists every live session of every account: name, config dir, status, folder, address and session id. `peerctl sessions <name>` prints only the address, `uds:/tmp/cc-socks/<pid>.sock`, and `SendMessage` to that address reaches it.
- **A session can be renamed while it runs; its address holds until it exits.** A brief tells a peer to reach you by your address from `sessions <your name>`, never by your name. `start --parent <your name>` puts that address in the peer's system prompt, and refuses a name that does not match exactly one live session.
- **Never ask a session for an action your own session was refused**: that launders the person's permission decision.

## Restart yourself on another account

On "rebirth", or when the person wants this session on another Claude account, run `peerctl rebirth <account>` yourself as the last call of the turn. It returns at once, restarts this session once the turn ends, conversation kept, and has the next turn carry on.

- **Pass the account the person named, else the one you are not on.** With no account the launcher picks, and it can pick the one you are on.
- **Never write a `--resume` line of your own for the person to type**: an id cut short on the screen opens nothing.
- **Your subagents and background jobs end with the restart**: let them finish or save their state first. Peers keep running.
- **An account missing from `CLAUDE_ACCOUNTS` is refused** and the session stays open. Where that variable is unset, no name is checked, so spell it right.
- **A peer restarts in its own window**, under its name and with the options it was started with.
- **A session the person started restarts in their terminal** when a shell wrapper started it with `CC_HANDOFF`, as the launcher part's `cc` does. It keeps the model of its last reply. Its other start options, such as `--add-dir` or an effort, go back to the defaults.
- **Any other session stays open**, and `rebirth` prints the whole resume line for the person to run after they exit.
- **A session stopped at its usage limit takes no turn**, so the person types `! peerctl rebirth <account>` at its prompt.
- **It gives up after 10 minutes** when the turn does not end, and the session stays where it is.

## Traps

- **`peerctl` needs the allow rule `Bash(peerctl:*)`**, which this part's `[permissions]` writes into the settings of the scope that turns it on. Without it, the auto-mode check refuses to start a session that may itself run `peerctl` ("Create Unsafe Agents"), and the person starts the peer in a terminal of their own.
- **Never approve a peer's permission prompt**: that approves for the person. `peerctl watch <name>` stops at one and prints it; press `peerctl key <name> esc` and tell the person what it asked for, or leave it for the person to answer in the peer's window.
- **An `--add-dir` folder the peer's account has not trusted stops it at a trust prompt** before its first task. It is a permission prompt: leave it for the person, and tell them the peer waits there; the typed task is kept and runs once they answer. An answer given there lasts one session; the lasting fix is the person's, once per Claude account: start `claude` inside the folder and trust it.
- **Find a peer or a session through peerctl, never a process listing**: `peerctl list` names every peer with its pid, `sessions` names every session, and `stop` ends a peer.
- **A peer that stops at a usage limit moves with `move <name> [account]`**: it resumes the same session under the same name on that account, or the one the launcher picks now, so type it `continue` after.
- **The name comes first**, before any option; `peerctl` refuses a name that starts with `-` or belongs to a live peer.
- **A peer that dies keeps its window**: `list` shows it `dead`, `screen <name>` ends with `Pane is dead (status <code>, <time>)` under its last output. Read the cause there, then `stop <name>` removes the window; `start` on a dead name removes it too. A clean `/exit` closes the window by itself.
- **macOS has no `timeout` command.** `peerctl watch` takes its own limit in minutes.
- **A peer started with `--agent reviewer` has no `SendMessage`**: the role card drops it. Brief it to end its turn with the report, then `watch` it and read the report with `screen <name> 8000`.
- **`scripts/test_peerctl.py` is the suite**: `handbook test peers` runs it on its own tmux server against a fake `claude`.
