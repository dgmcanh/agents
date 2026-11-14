// Checks the extension against a fake vscode module; prints FAIL lines and exits 1 on any. Run: node test.js
const Module = require("module");
const cp = require("child_process");

const uri = (s) => { const u = new URL(s); return { path: u.pathname, query: u.search.slice(1), toString: () => s }; };
const Reason = { Unknown: 0, Shutdown: 1, Process: 2, User: 3, Extension: 4 };
let onClose, uriHandler;
const created = [];
const shown = [];
const executed = [];
const fake = {
  commands: { executeCommand(id) { executed.push(id); return Promise.resolve(); } },
  TerminalExitReason: Reason,
  ThemeIcon: class {},
  Uri: { parse: (s) => uri(s) },
  workspace: { name: `peer-tabs-test-${process.pid}` },
  window: {
    terminals: [],
    createTerminal(o) { const t = { name: o.name, args: o.shellArgs, creationOptions: o, exitStatus: undefined, show() { shown.push(t); } }; created.push(t); return t; },
    onDidCloseTerminal(cb) { onClose = cb; return { dispose() {} }; },
    registerUriHandler(h) { uriHandler = h; return { dispose() {} }; },
    showErrorMessage() {},
  },
};
const load = Module._load;
Module._load = function (req, ...rest) { return req === "vscode" ? fake : load.call(this, req, ...rest); };
const kills = [];
const views = new Set(["=view-revived", "=view-bare"]);
cp.execFile = (file, args, cb) => {
  if (args.includes("has-session")) return cb(views.has(args.at(-1)) ? null : new Error("no session"));
  if (file !== "ps") return kills.push(args.join(" "));
  const out = args.at(-1) === "4242" ? "/opt/homebrew/bin/tmux -L pc-sock new-session -s view-bare ; link-window -s peers:=bare\n" : "-zsh\n";
  cb(null, out);
};

const TMUX = ["/opt/homebrew/bin/tmux", "/usr/local/bin/tmux", "/usr/bin/tmux"].find(require("fs").existsSync);
// a peer tab VS Code revived after a reload: the extension's memory starts empty
const revived = { name: "revived", creationOptions: { shellPath: TMUX, shellArgs: ["-L", "pc-sock", "new-session", "-s", "view-revived"] }, exitStatus: undefined };
// a revived tab whose launch options VS Code dropped: only its process tells which peer it shows
const bare = { name: "bare", creationOptions: {}, processId: Promise.resolve(4242), exitStatus: undefined };
const shell = { name: "zsh", creationOptions: {}, processId: Promise.resolve(777), exitStatus: undefined, show() { shown.push(shell); } };
fake.window.terminals.push(revived, bare, shell);
const ext = require("./extension.js");
const context = { subscriptions: [], environmentVariableCollection: { replace() {} } };
ext.activate(context);

(async () => {
await new Promise((r) => setTimeout(r, 20));

let fail = 0;
const ok = (cond, label) => { console.log(`${cond ? "ok  " : "FAIL"} ${label}`); if (!cond) fail = 1; };
const open = (name) => uriHandler.handleUri(uri(`vscode://canhdm.peer-tabs/open?name=${name}&socket=pc-sock`));
const close = (t, reason) => { t.exitStatus = { code: 0, reason }; onClose(t); };

open("helper");
const helper = created.at(-1);
ok(helper && !helper.args.includes("set-hook"), "a peer tab sets no tmux hook, so one tab's detach never reaches another peer");
close(helper, Reason.Process);
ok(kills.length === 0, "a tab that closes because its peer exited kills nothing");

open("helper");
ok(created.length === 2, "the same peer gets a new tab once its old one closed");
close(created.at(-1), Reason.User);
ok(kills.at(-1) === "-L pc-sock kill-window -t peers:=helper", "a tab the person closes kills that peer's window on its own server");

open("coord");
close(created.at(-1), Reason.Shutdown);
ok(kills.length === 1, "a VS Code shutdown or reload kills no peer");

onClose({ name: "zsh", exitStatus: { code: 0, reason: Reason.User } });
ok(kills.length === 1, "closing a terminal that is no peer tab kills nothing");

open("restarted");
const stale = created.at(-1);
views.add("=view-restarted");
open("restarted");
ok(created.at(-1) === stale, "opening a peer whose tab is live and still shows it adds no second tab");
// a stop and a start a second apart: the old tab's tmux client has not exited yet, but its view session is gone
views.delete("=view-restarted");
open("restarted");
const fresh = created.at(-1);
ok(fresh !== stale, "a peer restarted before its old tab closed gets a new tab");
close(stale, Reason.Process);
views.add("=view-restarted");
open("restarted");
ok(created.at(-1) === fresh && kills.length === 1, "the old tab closing kills nothing and leaves the new tab as the peer's");

const before = created.length;
open("revived");
ok(created.length === before, "a peer tab revived after a reload is adopted, so opening that peer adds no second tab");
close(revived, Reason.User);
ok(kills.at(-1) === "-L pc-sock kill-window -t peers:=revived", "closing a revived peer tab kills its peer, read from the tab's own launch options");

const kept = created.length;
open("bare");
ok(created.length === kept, "a revived tab with no launch options is adopted by its process, so opening that peer adds no second tab");
close(bare, Reason.User);
ok(kills.at(-1) === "-L pc-sock kill-window -t peers:=bare", "closing a revived tab with no launch options kills its peer, read from its process");
const n = kills.length;
close(shell, Reason.User);
ok(kills.length === n, "closing a revived shell tab kills nothing");

// a crab's click: the window answers ok when it holds the session's tab, by peer name or by a pid of the session
const ask = (line) => new Promise((done) => {
  const c = require("net").connect(`/tmp/peer-tabs-peer-tabs-test-${process.pid}.sock`, () => c.write(line + "\n"));
  let got = "";
  c.on("data", (d) => { got += d; });
  c.on("close", () => done(got));
  setTimeout(() => { c.destroy(); done(got); }, 300);
});
open("clicked");
const clicked = created.at(-1);
ok((await ask("vscode://canhdm.peer-tabs/show?name=clicked&pids=34488,7002")) === "ok\n", "a click on a peer's crab is answered ok");
ok(shown.at(-1) === clicked && executed.at(-1) === "workbench.action.focusWindow", "the peer's tab shows and its window comes forward");
ok((await ask("vscode://canhdm.peer-tabs/show?name=self%202d&pids=34488,777,612")) === "ok\n", "a session in a plain terminal is found by a pid of its parents");
ok(shown.at(-1) === shell, "that terminal's tab shows");
const asked = executed.length;
ok((await ask("vscode://canhdm.peer-tabs/show?name=elsewhere&pids=1234,5678")) === "", "a window that holds no tab of the session answers nothing");
ok(executed.length === asked, "and stays where it is");

context.subscriptions.forEach((s) => s.dispose());
process.exit(fail);
})();
