# peer tabs

A VS Code extension for `../scripts/peerctl.py`. When a peer starts under a VS Code terminal, `peerctl start` opens `vscode://canhdm.peer-tabs/open?name=<peer>&socket=<server>`, and this extension adds a terminal tab with the `clawd-crab` icon from the `local.clawd-icon` extension. The tab's title is the peer name, fixed: VS Code 1.144 shows a title the process sets only once it matches `/claude\s*code/i`, and a peer's own title never does. The tab runs a tmux session grouped with `peers` on the peer's window; closing the tab ends that view session, the peer keeps running. The handler takes a peer name and a socket name matching `[A-Za-z0-9._-]+` and nothing else.

`peerctl close-tab` opens `vscode://canhdm.peer-tabs/close?pid=<shell pid>`, and the extension disposes the terminal whose process has that pid. A disposed tab shows no exit-code notice. The handler takes only a whole number above 1.

Build and install:

```sh
npx -y @vscode/vsce package --allow-missing-repository --skip-license -o peer-tabs.vsix
code --install-extension peer-tabs.vsix --force
```

The first URI makes VS Code ask once whether the extension may open it.
