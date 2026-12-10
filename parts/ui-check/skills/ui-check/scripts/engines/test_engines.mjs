// Drives engines.mjs in each engine over a local page: a read, a click, Space on a focused checkbox, typing, a page error, a shot.
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { open } from "./engines.mjs";

const dir = mkdtempSync(join(tmpdir(), "engines-"));
const page = join(dir, "page.html");
writeFileSync(page, `<!doctype html><title>kit</title><div style="height:2000px"></div><label><input type=checkbox id=a> A</label><input id=t><button onclick="setTimeout(() => { throw new Error('boom') })">x</button><script>window.keys = []; addEventListener("keydown", (e) => ["Shift", "Meta", "Control", "Alt"].includes(e.key) || keys.push((e.shiftKey ? "Shift+" : "") + e.key))</script>`);
for (const engine of process.argv.slice(2).length ? process.argv.slice(2) : ["webkit", "zen"]) {
  const d = await open(engine, { width: 800, height: 600, settle: 100 });
  try {
    assert.match(d.version, engine === "webkit" ? /^webkit \d/ : /^zen \S+ gecko \d/);
    await d.goto(`file://${page}`);
    assert.equal(await d.js("document.title"), "kit");
    assert.deepEqual(await d.js(([w, h]) => [innerWidth, innerHeight, w, h], 800, 600), [800, 600, 800, 600]);
    await d.click("#a");
    assert.equal(await d.js("document.querySelector('#a').checked"), true);
    await d.focus("#a");
    await d.press("Space");
    assert.equal(await d.js("document.querySelector('#a').checked"), false);
    await d.focus("#t");
    await d.type("ab");
    await d.press("Backspace");
    assert.equal(await d.js("document.querySelector('#t').value"), "a");
    await d.type("bc");
    await d.press("Meta+ArrowLeft");
    assert.deepEqual(await d.js("[document.querySelector('#t').value, document.querySelector('#t').selectionStart]"), ["abc", 0]);
    await d.press("Shift+End");
    assert.equal(await d.js("document.querySelector('#t').selectionEnd - document.querySelector('#t').selectionStart"), 3);
    await d.js("window.keys.length = 0");
    for (const key of ["F6", "Shift+F6", "Insert"]) await d.press(key);
    assert.deepEqual(await d.js("window.keys"), ["F6", "Shift+F6", "Insert"]);
    await assert.rejects(() => d.press("NoSuchKey"));
    if (engine === "webkit") {
      await d.click("button");
      await new Promise((r) => setTimeout(r, 200));
      assert.deepEqual(d.errors(), ["boom"]);
      await d.focus("#t");
      await d.insert("Z");
      assert.match(await d.js("document.querySelector('#t').value"), /Z/);
    }
    await d.shot(join(dir, `${engine}.png`));
    const png = readFileSync(join(dir, `${engine}.png`));
    assert.ok(png.readUInt32BE(20) >= 2000, `full page shot, got height ${png.readUInt32BE(20)}`);
    console.log(`ok ${d.version}`);
  } finally {
    await d.close();
  }
}
