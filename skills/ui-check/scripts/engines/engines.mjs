// One driver over WebKit (Playwright) and Gecko (Zen over geckodriver), so a probe writes its cases once for both.
// import { open } from "<this file>"; const d = await open("webkit" | "zen", { width, height })
import { writeFileSync } from "node:fs";

const kit = new URL(".", import.meta.url).pathname;
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

export async function open(engine, { width = 1440, height = 900, settle = 800, binary = "/Applications/Zen.app/Contents/MacOS/zen" } = {}) {
  if (engine === "webkit") {
    const { webkit } = await import("playwright");
    const browser = await webkit.launch();
    const page = await (await browser.newContext({ viewport: { width, height } })).newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    return {
      engine,
      version: `webkit ${browser.version()}`,
      page,
      goto: async (url) => { await page.goto(url); await pause(settle); },
      js: (src, ...args) => (typeof src === "function" ? page.evaluate(src, args) : page.evaluate(src)),
      click: (sel) => page.click(sel),
      focus: (sel) => page.focus(sel),
      press: (key) => page.keyboard.press(key === "Space" ? " " : key),
      type: (text) => page.keyboard.type(text),
      insert: (text) => page.keyboard.insertText(text),
      shot: (path) => page.screenshot({ path, fullPage: true }),
      errors: () => errors,
      close: () => browser.close(),
    };
  }
  if (engine !== "zen") throw new Error(`engine: webkit or zen, not ${engine}`);
  const { Builder, By, Key } = await import("selenium-webdriver");
  const firefox = (await import("selenium-webdriver/firefox.js")).default;
  const opts = new firefox.Options().setBinary(binary).addArguments("-headless", `--width=${width}`, `--height=${height}`);
  const driver = await new Builder()
    .forBrowser("firefox")
    .setFirefoxOptions(opts)
    .setFirefoxService(new firefox.ServiceBuilder(`${kit}bin/geckodriver`))
    .build();
  // --width sizes the window, and Zen's tab sidebar takes part of it: grow the window until the viewport is the size asked.
  const rect = await driver.manage().window().getRect();
  const [innerW, innerH] = await driver.executeScript("return [innerWidth, innerHeight]");
  await driver.manage().window().setRect({ width: rect.width + width - innerW, height: rect.height + height - innerH });
  const keys = { Space: Key.SPACE, Enter: Key.ENTER, Tab: Key.TAB, Escape: Key.ESCAPE, Backspace: Key.BACK_SPACE, Delete: Key.DELETE, Home: Key.HOME, End: Key.END, PageUp: Key.PAGE_UP, PageDown: Key.PAGE_DOWN, ArrowLeft: Key.ARROW_LEFT, ArrowRight: Key.ARROW_RIGHT, ArrowUp: Key.ARROW_UP, ArrowDown: Key.ARROW_DOWN, Insert: Key.INSERT, ...Object.fromEntries(Array.from({ length: 12 }, (_, i) => [`F${i + 1}`, Key[`F${i + 1}`]])) };
  const mods = { Meta: Key.META, Shift: Key.SHIFT, Control: Key.CONTROL, Alt: Key.ALT };
  const keyOf = (name) => {
    const k = keys[name] ?? mods[name] ?? ([...name].length === 1 ? name : undefined);
    if (k === undefined) throw new Error(`press: no Gecko key for ${name}`);
    return k;
  };
  // Playwright's "Meta+ArrowLeft" form: hold each modifier around the last key.
  const press = async (combo) => {
    const parts = combo.length > 1 ? combo.split("+").map(keyOf) : [combo];
    const held = parts.slice(0, -1);
    let a = driver.actions();
    for (const m of held) a = a.keyDown(m);
    a = a.sendKeys(parts.at(-1));
    for (const m of held.reverse()) a = a.keyUp(m);
    await a.perform();
  };
  return {
    engine,
    version: `zen ${(await driver.getCapabilities()).getBrowserVersion()} gecko ${await driver.executeScript("return navigator.userAgent.match(/rv:([\\d.]+)/)[1]")}`,
    driver,
    goto: async (url) => { await driver.get(url); await pause(settle); },
    js: (src, ...args) => driver.executeScript(typeof src === "function" ? `return (${src})(arguments[0])` : `return (${src}\n)`, args),
    click: async (sel) => (await driver.findElement(By.css(sel))).click(),
    focus: (sel) => driver.executeScript("document.querySelector(arguments[0]).focus()", sel),
    press,
    type: (text) => driver.actions().sendKeys(text).perform(),
    insert: () => Promise.reject(new Error("insert: geckodriver has no insertText")),
    shot: async (path) => writeFileSync(path, await driver.takeFullPageScreenshot(), "base64"),
    errors: () => ["not read: geckodriver has no page error hook"],
    close: () => driver.quit(),
  };
}
