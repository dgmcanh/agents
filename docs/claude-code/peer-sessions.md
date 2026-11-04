# Peer sessions, and how a person sits with them

A peer is a Claude Code session another session starts with `skills/park/scripts/peerctl.py`: the successor of a session's rebirth (`skills/park/references/rebirth.md`), or a helper a session coordinates. Every peer runs as a window of one tmux session, `peers`, on the tmux server `peerctl`, so a person can watch it and type in it. tmux comes from `brew install tmux`.

## Watch a peer and type in it

```sh
tmux -L peerctl attach -t peers
```

The status line at the bottom lists the peers as windows. `C-b <number>`, `C-b n` or a click on a name switches between them; `C-b d` leaves, with every peer still running. Typing goes to the peer like any terminal, and the agent's `peerctl type` keeps working while you are attached. The mouse wheel scrolls a peer's output: `mouse on` is set on this server.

## Peers as tabs in VS Code

With the `peer tabs` extension installed, a peer started from a Claude Code session in a VS Code terminal gets its own entry in the terminal list the moment it starts, in the background so the view and the focus stay on the terminal you are in, with the Claude crab icon, the peer name as its title and its TUI. On a rebirth the successor's tab takes the view only when the tab of the session that rebirths is the one you are looking at; a rebirth elsewhere leaves you where you are. The tab opens in the window of the terminal that started the peer, whichever window is active: the extension listens per window on a socket named after the workspace and hands its path to the window's terminals as `PEER_TABS_SOCK`. A terminal opened before the extension was installed has no socket, and a peer started there lands in the active window: open a fresh terminal once. The tab is a tmux session holding only that peer's window, linked from `peers`: close the tab and only the view ends, the peer keeps running; a peer that leaves on `/exit` takes its tab with it, a peer that died keeps the tab with `Pane is dead` on it. A peer started from a tabbed session gets a tab too, so a rebirth chain keeps its tabs. The extension lives in `skills/park/vscode-peer-tabs/`; its `README.md` holds the build and install lines, and VS Code asks once, on the first peer, whether the extension may open the URI.

Without the extension, or outside VS Code, the attach line above is the way in: one terminal tab shows every peer as a tmux window, and an attach with nobody attached lands on the newest peer. Running your own Claude Code inside that session (`tmux -L peerctl new -A -s peers`, then `claude`) puts the peers beside it as windows; on a rebirth the old session's `peerctl focus` moves your view to the successor. Window 0 of the session is a plain shell for you; `peerctl list` never shows it.

## What a window shows

- A live peer: the Claude Code TUI, the same as a session you started yourself.
- A peer that left on `/exit`: nothing, its window is gone.
- A peer that died: its last output with `Pane is dead (status <code>, <time>)` at the bottom, and `peerctl list` shows it `dead`. `peerctl stop <name>` removes the window.

## For agents

`uv run skills/park/scripts/peerctl.py` prints the commands; `skills/park/references/rebirth.md` holds the rebirth flow and the traps, the permission prompt a peer stops at among them.
