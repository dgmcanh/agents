#!/usr/bin/env node
// Raw CDP driver that never raises a window. Node 22+ (global WebSocket), no dependencies.
// Commands and examples: see SKILL.md.
const [port, cmd, ...rest] = process.argv.slice(2);
const http = async (path, method = "GET") =>
  (await fetch(`http://127.0.0.1:${port}${path}`, { method })).json();

const connect = async (url) => {
  const ws = new WebSocket(url);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  ws.call = (method, params = {}) => new Promise((res) => {
    const id = Math.floor(Math.random() * 1e6);
    const h = (e) => {
      const m = JSON.parse(e.data);
      if (m.id === id) { ws.removeEventListener("message", h); res(m.result ?? m.error); }
    };
    ws.addEventListener("message", h);
    ws.send(JSON.stringify({ id, method, params }));
  });
  return ws;
};

const browser = async () => connect((await http("/json/version")).webSocketDebuggerUrl);

const findTarget = async (needle) => {
  const list = await http("/json/list");
  const t = list.find((x) => x.id === needle) || list.find((x) => x.url.includes(needle));
  if (!t) { console.error(`no target matching ${needle}\n` + list.map((x) => `  ${x.type} ${x.url}`).join("\n")); process.exit(1); }
  return t;
};

const page = async (needle) => {
  const t = await findTarget(needle);
  const ws = await connect(t.webSocketDebuggerUrl);
  // a target created in the background is not loaded yet when createTarget returns;
  // touching it too early silently does nothing (a click lands on an empty document)
  for (let i = 0; i < 100; i++) {
    const r = await ws.call("Runtime.evaluate", { expression: "document.readyState", returnByValue: true });
    if (r?.result?.value === "complete") break;
    await new Promise((r) => setTimeout(r, 100));
  }
  return ws;
};

switch (cmd) {
  case "targets": {
    for (const t of await http("/json/list")) console.log(`${t.type}\t${t.id}\t${t.url}`);
    break;
  }
  case "open": {
    const bws = await browser();
    // background: true is the whole trick — a foreground tab (or PUT /json/new) activates the app
    const { targetId } = await bws.call("Target.createTarget", { url: rest[0], background: true });
    console.log(targetId);
    bws.close();
    break;
  }
  case "eval": {
    const ws = await page(rest[0]);
    const r = await ws.call("Runtime.evaluate", { expression: rest.slice(1).join(" "), returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) { console.error(r.exceptionDetails.exception?.description ?? JSON.stringify(r.exceptionDetails)); process.exit(1); }
    console.log(typeof r.result.value === "object" ? JSON.stringify(r.result.value) : r.result.value);
    ws.close();
    break;
  }
  case "click": {
    const ws = await page(rest[0]);
    const [x, y] = [Number(rest[1]), Number(rest[2])];
    for (const type of ["mousePressed", "mouseReleased"])
      await ws.call("Input.dispatchMouseEvent", { type, x, y, button: "left", clickCount: 1, buttons: 1 });
    ws.close();
    break;
  }
  case "type": {
    const ws = await page(rest[0]);
    await ws.call("Input.insertText", { text: rest.slice(1).join(" ") });
    ws.close();
    break;
  }
  case "shot": {
    const ws = await page(rest[0]);
    const path = rest[1] ?? "shot.png";
    const flags = rest.slice(2);
    const viewportOnly = flags.includes("--viewport");
    const width = Number(flags.find((f) => f.startsWith("--width="))?.slice(8)) || 0;
    const m = await ws.call("Page.getLayoutMetrics");
    const content = m.cssContentSize ?? m.contentSize;
    if (!viewportOnly || width) {
      await ws.call("Emulation.setDeviceMetricsOverride", {
        width: width || Math.ceil(content.width),
        height: viewportOnly ? Math.ceil((m.cssVisualViewport ?? m.visualViewport).clientHeight) : Math.ceil(content.height),
        deviceScaleFactor: 2,
        mobile: false,
      });
      // a width change reflows; the page needs a moment before its new height is real
      if (width && !viewportOnly) {
        await new Promise((r) => setTimeout(r, 400));
        const m2 = await ws.call("Page.getLayoutMetrics");
        const c2 = m2.cssContentSize ?? m2.contentSize;
        await ws.call("Emulation.setDeviceMetricsOverride", { width, height: Math.ceil(c2.height), deviceScaleFactor: 2, mobile: false });
      }
    }
    const r = await ws.call("Page.captureScreenshot", { format: "png", captureBeyondViewport: !viewportOnly });
    await ws.call("Emulation.clearDeviceMetricsOverride");
    if (!r.data) { console.error(JSON.stringify(r)); process.exit(1); }
    (await import("node:fs")).writeFileSync(path, Buffer.from(r.data, "base64"));
    console.log(path);
    ws.close();
    break;
  }
  case "extid": {
    const bws = await browser();
    const { extensions } = await bws.call("Extensions.getExtensions");
    const want = rest[0]?.replace(/\/$/, "");
    const hit = extensions.find((e) => !want || e.path.replace(/\/$/, "") === want);
    console.log(hit ? `EXT_ID=${hit.id}` : `EXT_ID_UNRESOLVED=${JSON.stringify(extensions.map((e) => e.path))}`);
    bws.close();
    break;
  }
  case "action": {
    const bws = await browser();
    const { targetInfos } = await bws.call("Target.getTargets", { filter: [{ type: "tab" }] });
    const tab = targetInfos.find((t) => !t.url.startsWith("chrome-extension://"));
    if (!tab) { console.error("no ordinary tab to click the action against; open one first"); process.exit(1); }
    const r = await bws.call("Extensions.triggerAction", { id: rest[0], targetId: tab.targetId });
    if (r.message) { console.error(`error: ${r.message}`); process.exit(1); }
    // the popup takes a second or two to appear; report the target so the caller can drive it
    for (let i = 0; i < 40; i++) {
      const t = (await http("/json/list")).find((x) => x.url.startsWith(`chrome-extension://${rest[0]}`) && x.type === "page");
      if (t) { console.log(t.id); bws.close(); process.exit(0); }
      await new Promise((r) => setTimeout(r, 250));
    }
    console.error("action triggered but no popup page appeared");
    process.exit(1);
    bws.close();
    break;
  }
  case "close": {
    const t = await findTarget(rest[0]);
    const bws = await browser();
    await bws.call("Target.closeTarget", { targetId: t.id });
    bws.close();
    break;
  }
  default:
    console.error("commands: targets | open <url> | eval <target> <expr> | click <target> <x> <y> | type <target> <text> | extid [distPath] | action <extId> | shot <target> <file.png> [--viewport] [--width=N] | close <target>");
    process.exit(2);
}
