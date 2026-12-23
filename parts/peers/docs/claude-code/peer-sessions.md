# Peer sessions, and how a person sits with them

A peer is a Claude Code session another session starts with `peerctl`, such as a helper a session coordinates. Every peer but a headless one runs as a window of one tmux session, `peers`, on the tmux server `peerctl`, so a person can watch it and type in it. tmux comes from `brew install tmux`.

## Watch a peer and type in it

```sh
tmux -L peerctl attach -t peers
```

The status line at the bottom lists the peers as windows. `C-b <number>`, `C-b n` or a click on a name switches between them; `C-b d` leaves, with every peer still running. Typing goes to the peer like any terminal, and the agent's `peerctl type` keeps working while you are attached. The mouse wheel scrolls a peer's output: `mouse on` is set on this server.

## A tab per peer, from a hook

A terminal or an editor can give each peer a tab of its own through `PEERCTL_HOOK`, the program `peerctl` runs when it starts or focuses a peer: `<hook> env` prints `KEY=VALUE` lines the peer's command gets, so the peers it starts reach the same terminal; `<hook> start <name> <socket>` runs once the peer's window exists, and its first line ends the start's own; `<hook> focus <name> <socket> <caller>` runs on `peerctl focus`, with the caller's peer name, or the pid of the shell around its Claude Code. A hook that is missing, fails or takes over 10 seconds changes nothing; the peer still starts.

Without a hook, the attach line above is the way in: one terminal tab shows every peer as a tmux window, and an attach with nobody attached lands on the newest peer. Running your own Claude Code inside that session (`tmux -L peerctl new -A -s peers`, then `claude`) puts the peers beside it as windows; a session's `peerctl focus` moves your view to its peer. Window 0 of the session is a plain shell for you; `peerctl list` never shows it.

## A mark for each restart

`peerctl rebirth` and `peerctl move` end a session and resume it under the same session id a few seconds later. Just before the end, `peerctl` makes the empty file `~/.claude/handoff/restart-<session id>`. A tool that shows the live sessions can read its modification time to tell a restart from an end. `peerctl` never deletes the file.

## A headless peer

`peerctl run` starts a peer as `claude -p`, with no window and no tab. A session uses it for a one-shot job such as a review. The run never stops at a permission prompt: the call is denied, and the session that started the run reports the denial to you. To see what the run did, read the log file the session names, or open the session with `claude --resume <session id>` once the run has ended.

## Which Claude account a peer runs on

A peer runs on the account of the session that starts it, because `peerctl start` and `peerctl run` pass on that session's `CLAUDE_CONFIG_DIR`. To pick the account per session, export `CLAUDE_LAUNCHER` in your shell with the path of a script that sets `CLAUDE_CONFIG_DIR` and ends with `exec claude "$@"`. `peerctl start` and `peerctl run` then run that script in place of `claude` and pass the variable on, so every peer picks its account the same way. The script has to end in `exec`, so the peer's process is still named `claude` and `peerctl focus` finds it.

`multi-account.md` says which parts of the config every account shares, the list of live sessions among them, so a session messages a session on another account by its name. `peerctl sessions` lists the sessions of every account with their address, `uds:/tmp/cc-socks/<pid>.sock`, for an account folder the launcher has not linked yet.

## What a window shows

- A live peer: the Claude Code TUI, the same as a session you started yourself.
- A peer that left on `/exit`: nothing, its window is gone.
- A peer that died: its last output with `Pane is dead (status <code>, <time>)` at the bottom, and `peerctl list` shows it `dead`. `peerctl stop <name>` removes the window.

## For agents

`peerctl` prints the commands; `skills/peers/SKILL.md` holds the traps, the permission prompt a peer stops at among them, and how to message a session on another account.

A peer whose background agent finishes while it sits idle can lose the result to a `Compacted while idle` run and never take a turn; its transcript ends on that notice. The `carry on` in its input box is Claude Code's dim suggestion, not typed text, so `peerctl key <name> enter` sends nothing. Wake it with `peerctl type <name> "<what finished and what to read>"`.
