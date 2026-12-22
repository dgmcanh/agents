# peer tabs

A VS Code extension for the peers part's `peerctl.py`, reached through `hook.py`, its `PEERCTL_HOOK`. Each window listens on `/tmp/peer-tabs-<workspace name>.sock` and sets `PEER_TABS_SOCK` to that path in its terminals, so a peer started from a terminal gets its tab in that terminal's window, whichever window is active; a `vscode://` URI would reach the active window and focus it. When a peer starts under a VS Code terminal, `peerctl start` runs the hook, which sends `vscode://canhdm.peer-tabs/open?name=<peer>&socket=<server>` over that socket, or opens it as a URI when the terminal has no socket, and this extension adds a terminal tab in the background, the person's own terminal keeps the view and the focus, with the `clawd-crab` icon from the `local.clawd-icon` extension. The tab's title is the peer name, fixed: VS Code 1.144 shows a title the process sets only once it matches `/claude\s*code/i`, and a peer's own title never does. The tab runs a tmux session grouped with `peers` on the peer's window; when the person closes the tab, the extension kills the peer's window, so the peer ends with its tab and never runs on in the background. A tab that closes because its peer exited, or because VS Code shut down or reloaded, kills nothing. `node test.js` checks that against a fake `vscode` module. The handler takes a peer name and a socket name matching `[A-Za-z0-9._-]+` and nothing else.

`peerctl focus` runs the hook, which opens `vscode://canhdm.peer-tabs/focus?name=<peer>&socket=<server>&from=<caller>`, with `from` the caller's own shell pid, or its peer name when the caller is a peer. The extension shows the peer's tab only when the active terminal is the caller's: a focus from the tab the person is watching lands them on the peer, a focus from elsewhere moves nothing.

Build and install:

```sh
npx -y @vscode/vsce package --allow-missing-repository --skip-license -o peer-tabs.vsix
code --install-extension peer-tabs.vsix --force
```

The first URI makes VS Code ask once whether the extension may open it.

An app that lists the sessions writes `vscode://canhdm.peer-tabs/show?name=<session>&pids=<pid>,<parent pid>,...` to every window's socket when one is clicked. The window that holds the session's tab, the peer tab of that name or the terminal whose shell is one of the pids, shows it, brings itself to the front with `workbench.action.focusWindow` (VS Code 1.128 and later) and answers `ok` on the socket; a window without it closes the connection and answers nothing.
