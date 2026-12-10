const cp = require("child_process");
const fs = require("fs");
const net = require("net");
const vscode = require("vscode");

const TMUX = ["/opt/homebrew/bin/tmux", "/usr/local/bin/tmux", "/usr/bin/tmux"].find(fs.existsSync);
const NAME = /^[A-Za-z0-9._-]+$/;
const tabs = new Map();
const revived = new Map();

function openTab(name, socket) {
  const live = tabs.get(name);
  if (!live || live.exitStatus !== undefined) return createTab(name, socket);
  // a peer stopped and started again within a second keeps a tab that still looks live, though its view session is gone
  cp.execFile(TMUX, ["-L", socket, "has-session", "-t", `=view-${name}`], (err) => err && createTab(name, socket));
}

function createTab(name, socket) {
  // the tab opens in the background: a shown tab takes the view from the terminal the person is typing in
  // the tab's own session holds only the peer's window, linked from `peers`: it ends when that window closes
  const view = `view-${name}`;
  const args = ["-L", socket, "new-session", "-s", view, ";", "link-window", "-s", `peers:=${name}`, "-t", `${view}:`];
  args.push(";", "kill-window", "-t", `${view}:0`, ";", "set-option", "destroy-unattached", "on");
  const tab = vscode.window.createTerminal({ name, shellPath: TMUX, shellArgs: args, iconPath: new vscode.ThemeIcon("clawd-crab") });
  tabs.set(name, tab);
}

// the peer a tab shows: from its launch options, or for a tab VS Code revived after a reload, from its process
function peerOf(t) {
  const o = t.creationOptions || {}, a = Array.isArray(o.shellArgs) ? o.shellArgs : [];
  const view = a[a.indexOf("-s") + 1] || "";
  if (o.shellPath !== TMUX || a[0] !== "-L" || !NAME.test(a[1] || "") || !view.startsWith("view-") || !NAME.test(view.slice(5))) return revived.get(t);
  return { name: view.slice(5), socket: a[1] };
}

async function adopt(t) {
  const known = peerOf(t), pid = known ? undefined : await t.processId;
  const take = (peer) => { if (peer && t.exitStatus === undefined) tabs.set(peer.name, t); };
  if (known || !pid) return take(known);
  cp.execFile("ps", ["-o", "args=", "-p", String(pid)], (err, out) => {
    const m = / -L ([A-Za-z0-9._-]+) new-session -s view-([A-Za-z0-9._-]+)/.exec(err ? "" : String(out));
    if (!m) return;
    revived.set(t, { name: m[2], socket: m[1] });
    take(revived.get(t));
  });
}

// a tab the person closes ends its peer; a tmux client-detached hook fired for every tab's session once one peer exited
function onClosed(t) {
  const peer = peerOf(t);
  if (!peer) return;
  if (tabs.get(peer.name) === t) tabs.delete(peer.name);
  revived.delete(t);
  if (t.exitStatus?.reason === vscode.TerminalExitReason.User) cp.execFile(TMUX, ["-L", peer.socket, "kill-window", "-t", `peers:=${peer.name}`], () => {});
}

// the tab takes the view only when the caller's own terminal holds it: a rebirth lands where the person is, nothing else moves them
async function focusTab(name, from) {
  const tab = tabs.get(name), active = vscode.window.activeTerminal;
  if (!tab || !active) return;
  const held = /^\d+$/.test(from) ? (await active.processId) === Number(from) : active === tabs.get(from);
  if (held) tab.show(true);
}

// disposing the tab, unlike a shell killed by a signal, shows no exit-code notice
async function closeTab(pid) {
  for (const t of vscode.window.terminals) if ((await t.processId) === pid) return t.dispose();
}

// a crab's click: this window's tab of the session, by peer name or by one of its pids, shows and the window comes forward
async function showTab(name, pids, reply) {
  let tab = tabs.get(name);
  for (const t of tab ? [] : vscode.window.terminals) if (pids.includes(await t.processId)) { tab = t; break; }
  if (!tab) return reply(null);
  tab.show(false);
  await vscode.commands.executeCommand("workbench.action.focusWindow");
  reply("ok\n");
}

function handle(uri, reply = () => {}) {
  const q = new URLSearchParams(uri.query);
  if (uri.path === "/show") {
    const pids = (q.get("pids") || "").split(",").map(Number).filter((p) => Number.isInteger(p) && p > 1);
    return showTab(q.get("name") || "", pids, reply);
  }
  if (uri.path === "/close") {
    const pid = Number(q.get("pid"));
    if (!Number.isInteger(pid) || pid <= 1) return vscode.window.showErrorMessage(`peer-tabs: refused ${uri.toString()}`);
    return closeTab(pid);
  }
  const name = q.get("name") || "";
  const socket = q.get("socket") || "peerctl";
  if (uri.path === "/focus") {
    const from = q.get("from") || "";
    if (!NAME.test(name) || !NAME.test(from)) return vscode.window.showErrorMessage(`peer-tabs: refused ${uri.toString()}`);
    return focusTab(name, from);
  }
  if (!TMUX) return vscode.window.showErrorMessage("peer-tabs: tmux not found, brew install tmux");
  if (!NAME.test(name) || !NAME.test(socket)) return vscode.window.showErrorMessage(`peer-tabs: refused ${uri.toString()}`);
  openTab(name, socket);
}

// each window listens on its own socket and hands the path to its terminals: a peer started from a terminal lands in that
// terminal's window, where a vscode:// URI lands in the active window and focuses it
function listen(context) {
  const sock = `/tmp/peer-tabs-${(vscode.workspace.name || "window").replace(/[^A-Za-z0-9._-]/g, "_")}.sock`;
  context.environmentVariableCollection.description = "peer tabs: the socket of this window, for peerctl";
  context.environmentVariableCollection.replace("PEER_TABS_SOCK", sock);
  fs.rmSync(sock, { force: true });
  const reply = (c) => (text) => (text ? c.end(text) : c.end());
  const server = net.createServer((c) => c.on("data", (d) => String(d).split("\n").filter(Boolean).forEach((l) => handle(vscode.Uri.parse(l), reply(c)))));
  server.listen(sock);
  context.subscriptions.push({ dispose: () => { server.close(); fs.rmSync(sock, { force: true }); } });
}

function activate(context) {
  vscode.window.terminals.forEach(adopt);
  listen(context);
  context.subscriptions.push(vscode.window.registerUriHandler({ handleUri: handle }), vscode.window.onDidCloseTerminal(onClosed));
}

module.exports = { activate, deactivate() {} };
