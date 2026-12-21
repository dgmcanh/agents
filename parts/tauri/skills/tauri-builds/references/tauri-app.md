# Driving a Tauri app

A Tauri app is a webview over a Rust process, so almost every check runs inside the webview — DOM clicks, locators, assertions through a socket into the app — with no pointer, no focus steal and no human interruption. The pointer recipe of the manual test skill's macOS app reference stays what it is: the tool for the native shell — menus, traffic lights, window placement, full screen, native dialogs — and for any app with no webview. Which of the two may run at all is the manual test skill's drive-mode rule.

## The drive

[tauri-plugin-playwright](https://github.com/srsholmes/tauri-playwright) embeds a drive server in the app behind a Rust feature, and `@srsholmes/tauri-playwright` gives tests a Playwright-shaped API over its Unix socket (`/tmp/tauri-playwright.sock`): auto-waiting locators (`locator(css)`, `getByTestId`, `getByRole`), `fill`, `click`, `press`, retrying `expect` matchers, `listWindows()` and `waitForWindow(predicate)` for windows made at runtime, `window(label)` to scope to one. Everything executes as JavaScript in the real WKWebView — DOM events, not OS input — so the human keeps the pointer and the keyboard.

The wiring, as the first app that took it has it:

- **The Rust crate**: the plugin is an optional dependency behind an `e2e-testing` feature; the builder registers it under `#[cfg(feature = "e2e-testing")]`. A shipped bundle never contains it.
- **No focus steal — the policy alone is not enough.** The e2e build sets the macOS accessory activation policy (`app.set_activation_policy(ActivationPolicy::Accessory)`), `builder.activate_ignoring_other_apps(false)` (tauri 2.12 and later), so the launch activates the app only when no other app is active, and `"focus": false` on its windows; launch it directly or with `open -g`, never a plain `open`. Every explicit `set_focus()` in the app still takes the user's focus, since tao's always calls `activateIgnoringOtherApps(true)`. Route them through one helper that no-ops under the feature, and clear `WindowConfig.focus` on windows the app builds at runtime. Proof is measured, not felt: `lsappinfo front` before and after the launch, the window opens and the spec run — all the same — and the human at the machine confirming they never lost focus.
- **Capabilities**: the plugin's ACL permission (`playwright:default`, windows covering every label tests target) lives **inline in the overlay config** (`tauri.e2e.conf.json`, under `app.security.capabilities`, next to the `"default"` identifier). Never as a file under `capabilities/` — `tauri-build` validates every file there on every build, selection or not, and a plain build fails on the unknown plugin's permission. The overlay only exists for runs that pass `--config`, so plain builds never see it.
- **Tests**: `playwright.config.ts` with one project, `use: { mode: "tauri" }`, specs under `e2e/`. The fixture comes from `createTauriTest({ devUrl })`; in tauri mode it assumes the app is already running. Specs are plain node — they may also read the app's data files and spawn its CLI, which turns a UI click into a full-stack assertion.
- **A built binary takes no `devUrl`.** With one set, the fixture points the webview at that address before every test (tauri-playwright 0.4.1, `dist/index.js:1715`), so a spec run on a `tauri build` binary drives whatever frontend another session serves on that port, or times out. A frozen build's spec calls `createTauriTest({ mcpSocket })` alone, and starts from an empty data folder, since the app reopens the last run's repository and tab.

## The shape of a run

1. **Start the app under test**: `bun run tauri dev --features e2e-testing --config src-tauri/tauri.e2e.conf.json`, in the background. Its windows appear wherever the app last saved them and, under the accessory policy, take no focus. A debug build keeps its own helper socket and CLI, so the installed release app is untouched.
2. **Readiness is the plugin socket**: wait until `/tmp/tauri-playwright.sock` exists; never a fixed sleep.
3. **Arrange state through the app's own surfaces** — its CLI, its files — not through the UI, unless the UI is the thing under test.
4. **Run the specs**: `bunx playwright test`. Evidence: the spec output, the state files the spec asserted, and window captures.
5. **Captures**: `screencapture -x -o -l <window id>` reads any window without touching focus or pointer, human present or not. The plugin's own `screenshot()` needs the app granted Screen Recording — the grant prompt interrupts, so take it only in a free-machine session.
   - **An e2e window kept out of the front can read as hidden and run no motion**, as a hidden Chrome tab does (the manual test skill's browser reference). On a harness manager app's e2e window (2026-12-11), `document.visibilityState` read `hidden` while the window still painted, and its transitions stood at their first frame.
   - WebKit suspends `requestAnimationFrame` and CSS animations on a hidden page ([Page.cpp](https://raw.githubusercontent.com/WebKit/WebKit/main/Source/WebCore/page/Page.cpp) `setIsVisibleInternal`). `backgroundThrottling: "disabled"` only sets the inactive scheduling policy ([wry](https://docs.rs/crate/wry/latest/source/src/wkwebview/mod.rs)), so it does not bring them back. A fully covered window paints nothing at all; the gotcha below says how to uncover it.
   - **So a component that unmounts when its exit transition ends keeps a closed dialog mounted beside the next one.** Wait on DOM state, and act on the open one, such as `[role=alertdialog][open]`. Before a capture, inject a style that sets `transition: none; animation: none` on every element, on `::backdrop` and on `::details-content`, so each element shows its resting state: a `<details>` whose content grows by a transition reads `open` and stays 0px tall without it.
6. **Tear down what you started, scoped**: stop the dev task you spawned and check its ports are free. Never a broad `pkill`. Killing the `bun run tauri dev` PID alone leaves its Vite server and the debug app running; stop the whole process group, as the harness's background-task stop does, then check that no `target/debug/<app>` process remains.

## A look check without the app

The UI check pass needs Chrome over CDP, which a WKWebView does not offer. Serve the UI on the project's own Vite config with Tauri's `mockIPC` (`@tauri-apps/api/mocks`) placed ahead of the app's entry script; every UI state then loads from a URL query in the headless browser's Chrome, with no app build and no file added to the repository. A node script in the board item's folder starts the server:

```js
const { createServer } = await import(pathToFileURL(`${root}/node_modules/vite/dist/node/index.js`).href)
const server = await createServer({
  root,
  configFile: `${root}/vite.config.ts`,
  server: { port, strictPort: true },
  plugins: [{ name: "mock-ipc", transformIndexHtml: { order: "pre", handler: (html) => html.replace(entry, `<script type="module">\n${mock}\n</script>\n${entry}`) } }],
})
await server.listen()
```

- **`mock` is the text of a module** that imports `mockIPC` and answers each command from `location.search`; `entry` is the `<script type="module" src="/src/main.tsx">` line of `index.html`. Vite resolves the bare import inside the inline module, and that module runs before the entry, so the first `invoke` meets the mock.
- **The inline config merges over the project's config file**, so its plugins (React, the CSS framework) still run; give it a port of its own beside the fixed port of `tauri dev`.
- **A state that only a click reaches is a query key the mock reads**: a write that fails (`fail=<command>`), a command that throws (`throw=<command>`), a slow answer that shows a busy control (`delay=<ms>`).
- **What it cannot show**: WKWebView's paint, the native window chrome (traffic lights, the drag region) and native popups such as a `<select>` list. Those stay on `screencapture -l` of the real app.

## Gotchas from the first run

- **The plugin's `fill` throws on a `<textarea>`** (`The HTMLInputElement.value setter can only be used on instances of HTMLInputElement`), and a plain value assignment is swallowed by React's value tracker besides. Fill a React field through `locator.evaluate`: the `HTMLTextAreaElement.prototype` (or `HTMLInputElement.prototype`) value setter, then `dispatchEvent(new Event("input", { bubbles: true }))`.
- **The plugin's raw `eval` takes one expression.** A list of statements sent as `{ type: "eval", script }` never answers and the client times out after 30 seconds with no error from the page; wrap them as `(async () => { …; return x })()`.
- **`cd <dir> && <app> &` records the subshell's PID in `$!`, not the app's**, so a stop by that PID leaves the window running. Put the `cd` on its own line before the backgrounded command.
- **A drive socket path over 103 characters never binds on macOS**: `sun_path` is 104 bytes, the trailing NUL included ([XNU sys/un.h](https://raw.githubusercontent.com/apple-oss-distributions/xnu/main/bsd/sys/un.h)). The app starts with no socket and logs `path must be shorter than SUN_LEN`, and a socket under a board item folder is past it. Put the socket in the scratchpad or `/tmp`.
- **The installed release and the dev build under test can run at once.** The pointer driver and window listings match by name, so pick windows by title or by the labels the plugin reports, and never kill by a name pattern.
- **A failed spec is the harness's bite proof**: the first run failed on the textarea fill before anything passed, which is the expected-fail evidence the testing runbook asks for.

- **A plain `tauri dev` launch, with no `e2e-testing` feature, may take the front app**: one run kept the front app and another took it, read with `lsappinfo front`. A check that must keep the user's focus runs the e2e build, wired as "No focus steal" above says, or names the steal in its record. A window config of `"focus": false` passed with `--config` does not stop it: the template's run of 2026-11-27 still took the front app.
- **A window launched from a background terminal can open behind the front app, and WebKit paints nothing while it is covered.** The page never renders, so a hide-until-painted app shows its blank backstop. `NSRunningApplication.activate` from another process is ignored since macOS 14; move the window where nothing covers it with `macapp-driver <app> place x y`, and it paints at once. A click into it then activates the app.
- **A wheel event from `macapp-driver scroll` may not reach a WKWebView**; reach a far item by keyboard instead (Tab into a radio group, then the arrows).

## What still needs the pointer

The webview cannot reach the native shell. Menu-bar items, traffic lights, window dragging between displays, full screen, and native file dialogs stay on the manual test skill's macOS pointer driver — batch those checks and run them in a free-machine session. A UI whose only trigger is a native menu is a pointer case, not a reason to bend the webview drive.

- **A webview click on a control that opens a native dialog puts that dialog on the user's screen**: a folder picker, a file picker, a message box. A stub of the dialog plugin's `invoke` from the page does not take, so in the default drive mode leave the click undriven, name it in the run record, and cover the handler with the component's own tests.
