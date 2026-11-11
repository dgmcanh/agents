# Peer sessions, and how a person sits with them

A peer is a Claude Code session another session starts with `skills/peers/scripts/peerctl.py`: the successor of a session's rebirth (`skills/park/references/rebirth.md`), or a helper a session coordinates. Every peer runs as a window of one tmux session, `peers`, on the tmux server `peerctl`, so a person can watch it and type in it. tmux comes from `brew install tmux`.

## Watch a peer and type in it

```sh
tmux -L peerctl attach -t peers
```

The status line at the bottom lists the peers as windows. `C-b <number>`, `C-b n` or a click on a name switches between them; `C-b d` leaves, with every peer still running. Typing goes to the peer like any terminal, and the agent's `peerctl type` keeps working while you are attached. The mouse wheel scrolls a peer's output: `mouse on` is set on this server.

## Peers as tabs in VS Code

With the `peer tabs` extension installed, a peer started from a Claude Code session in a VS Code terminal gets its own entry in the terminal list the moment it starts, in the background so the view and the focus stay on the terminal you are in, with the Claude crab icon, the peer name as its title and its TUI. On a rebirth the successor's tab takes the view only when the tab of the session that rebirths is the one you are looking at; a rebirth elsewhere leaves you where you are. The tab opens in the window of the terminal that started the peer, whichever window is active: the extension listens per window on a socket named after the workspace and hands its path to the window's terminals as `PEER_TABS_SOCK`. A terminal opened before the extension was installed has no socket, and a peer started there lands in the active window: open a fresh terminal once. The tab is a tmux session holding only that peer's window, linked from `peers`: close the tab and the peer ends with it, so no peer runs on in the background with no tab, while a VS Code reload leaves every peer running; a peer that leaves on `/exit` takes its tab with it, a peer that died keeps the tab with `Pane is dead` on it. A peer started from a tabbed session gets a tab too, so a rebirth chain keeps its tabs. The extension lives in `skills/peers/vscode-peer-tabs/`; its `README.md` holds the build and install lines, and VS Code asks once, on the first peer, whether the extension may open the URI.

Without the extension, or outside VS Code, the attach line above is the way in: one terminal tab shows every peer as a tmux window, and an attach with nobody attached lands on the newest peer. Running your own Claude Code inside that session (`tmux -L peerctl new -A -s peers`, then `claude`) puts the peers beside it as windows; on a rebirth the old session's `peerctl focus` moves your view to the successor. Window 0 of the session is a plain shell for you; `peerctl list` never shows it.

## Which Claude account a peer runs on

A peer runs on the account of the session that starts it, because `peerctl start` passes on that session's `CLAUDE_CONFIG_DIR`. To pick the account per session, export `CLAUDE_LAUNCHER` in your shell with the path of a script that sets `CLAUDE_CONFIG_DIR` and ends with `exec claude "$@"`. `peerctl start` then runs that script in place of `claude` and passes the variable on, so every peer and every rebirth successor picks its account the same way. The script has to end in `exec`, so the peer's process is still named `claude` and `peerctl close-tab` finds it.

`multi-account.md` says which parts of the config every account shares, the list of live sessions among them, so a session messages a session on another account by its name. `peerctl sessions` lists the sessions of every account with their address, `uds:/tmp/cc-socks/<pid>.sock`, for an account folder the launcher has not linked yet.

## What a window shows

- A live peer: the Claude Code TUI, the same as a session you started yourself.
- A peer that left on `/exit`: nothing, its window is gone.
- A peer that died: its last output with `Pane is dead (status <code>, <time>)` at the bottom, and `peerctl list` shows it `dead`. `peerctl stop <name>` removes the window.

## For agents

`uv run skills/peers/scripts/peerctl.py` prints the commands; `skills/peers/SKILL.md` holds the traps, the permission prompt a peer stops at among them, and how to message a session on another account; `skills/park/references/rebirth.md` holds the rebirth flow.

A peer whose background agent finishes while it sits idle can lose the result to a `Compacted while idle` run and never take a turn; its transcript ends on that notice. The `carry on` in its input box is Claude Code's dim suggestion, not typed text, so `peerctl key <name> enter` sends nothing. Wake it with `peerctl type <name> "<what finished and what to read>"`.
