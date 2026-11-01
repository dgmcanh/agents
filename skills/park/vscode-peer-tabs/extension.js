const fs = require("fs");
const vscode = require("vscode");

const TMUX = ["/opt/homebrew/bin/tmux", "/usr/local/bin/tmux", "/usr/bin/tmux"].find(fs.existsSync);
const NAME = /^[A-Za-z0-9._-]+$/;
const tabs = new Map();

function openTab(name, socket) {
  const live = tabs.get(name);
  if (live && live.exitStatus === undefined) return live.show(true);
  // the tab's own session holds only the peer's window, linked from `peers`: it ends when that window closes
  const view = `view-${name}`;
  const args = ["-L", socket, "new-session", "-s", view, ";", "link-window", "-s", `peers:=${name}`, "-t", `${view}:`];
  args.push(";", "kill-window", "-t", `${view}:0`, ";", "set-option", "destroy-unattached", "on");
  const tab = vscode.window.createTerminal({ name, shellPath: TMUX, shellArgs: args, iconPath: new vscode.ThemeIcon("clawd-crab") });
  tabs.set(name, tab);
  tab.show(true);
}

// disposing the tab, unlike a shell killed by a signal, shows no exit-code notice
async function closeTab(pid) {
  for (const t of vscode.window.terminals) if ((await t.processId) === pid) return t.dispose();
}

function activate(context) {
  context.subscriptions.push(
    vscode.window.registerUriHandler({
      handleUri(uri) {
        const q = new URLSearchParams(uri.query);
        if (uri.path === "/close") {
          const pid = Number(q.get("pid"));
          if (!Number.isInteger(pid) || pid <= 1) return vscode.window.showErrorMessage(`peer-tabs: refused ${uri.toString()}`);
          return closeTab(pid);
        }
        const name = q.get("name") || "";
        const socket = q.get("socket") || "peerctl";
        if (!TMUX) return vscode.window.showErrorMessage("peer-tabs: tmux not found, brew install tmux");
        if (!NAME.test(name) || !NAME.test(socket)) return vscode.window.showErrorMessage(`peer-tabs: refused ${uri.toString()}`);
        openTab(name, socket);
      },
    })
  );
}

module.exports = { activate, deactivate() {} };
