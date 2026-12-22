# Driving a real browser

Every browser check runs through **`agent-browser`** — a Rust CLI over CDP with its own Chrome for Testing.

```bash
npm i -g agent-browser && agent-browser install   # once per machine
agent-browser doctor                              # when a command fails oddly
```

**The command reference ships with the binary and always matches the installed version. Read it, do not learn the commands from here:**

```bash
agent-browser skills list          # core, dogfood, derive-client, electron, slack, ...
agent-browser skills get core      # the usage guide — snapshot/refs, waits, auth, tabs, network
agent-browser skills get core --full   # plus references/ and templates/
agent-browser skills get dogfood   # systematic exploratory QA of a whole app, with a report template
```

This page holds only what those skills do not: the rules this workspace adds, and what was measured here.

## Take your own session, always

```bash
S=$(agent-browser session id --scope worktree --prefix <skill-or-task>)
agent-browser --session "$S" open http://localhost:5173
agent-browser --session "$S" set viewport 1920 1080 2
```

**Set the viewport right after the first `open`.** The headless default is 1280×577 at 1×, which crops a page and blurs text in a screenshot. Measured: `set viewport 1920 1080 2` gives a 3840×2160 PNG and holds across navigation in the session; `--args "--window-size=1920,1080"` gave only 1920×937 at 1×. There is no config key or env var for a default viewport, so set it again after every `close`.

The unnamed `default` session is **one browser shared by every agent on the machine**. Working in it hijacks another agent's page or navigates away from what the user left open. Derive the id once, pass `--session "$S"` on every command, and end with `agent-browser --session "$S" close`.

## Never take the user's screen

**Headless is the default and it is the guarantee.** Measured on this machine: `agent-browser open` left the frontmost app unchanged (`lsappinfo info -only name $(lsappinfo front)` before and after). `--headed` raises a real window, so it runs only in the hand-over mode of the `manual-test` skill's drive modes.

## Keep the login instead of repeating it

```bash
agent-browser --session "$S" --restore --restore-check-text "Dashboard" open http://localhost:5173
```

`--restore` auto-saves and reloads cookies and `localStorage` under the session key, so a logged-in session survives `close`. `--restore-check-text` (or `--restore-check-url`, `--restore-check-fn`) makes a stale restore fail loudly instead of leaving you on a login page you then read as a bug.

Credentials on the command line land in shell history. For anything not a local throwaway account use the vault — `agent-browser auth save <name> --password-stdin`, then `agent-browser auth login <name>`.

## Evidence comes off the same session

| Evidence | Command |
| --- | --- |
| Screenshot — page, element, full scroll height | `screenshot [selector] [path]`, `--full` |
| Screenshot for a multimodal read | `screenshot --annotate` — label `[N]` maps to ref `@eN` |
| Console output | `console`, `console --json` |
| Uncaught page errors | `errors` |
| Every API call the UI made, with status | `network requests --type xhr,fetch`, `--status 400-599` |
| A whole run's traffic, bodies included | `network har start` / `har stop out.har` |
| Visual regression against a baseline | `diff screenshot --baseline before.png` |
| Accessibility | `a11y --tags wcag2a,wcag2aa` |

`network requests` is per browser lifetime — a relaunch empties it, so capture before you close.

## Still needs the user's screen

- **The real OS clipboard.** `clipboard read` and `clipboard write` both fail headless with `NotAllowedError: ... permission denied`. A check that reads the macOS pasteboard back needs the screen, and the pasteboard is one shared resource: such checks run at once read each other's writes.
- **A native permission prompt** (clipboard, camera, notifications). Headless draws no prompt UI, so the request is denied outright.
- **A platform authenticator**: Touch ID, the passkey sheet, any native WebAuthn UI. It is browser chrome, not DOM.
- **Anything else the browser draws itself**: a download shelf, a print dialog, a file picker.

## Unpacked MV3 extensions

Load the extension at launch through `--args`, never through agent-browser's own `--extension` flag, then attach `~/.handbook/parts/testing/skills/manual-test/scripts/cdp.mjs` to the same browser for what only CDP can do: reading back the id the browser gave a dist, and a real toolbar-icon click.

```bash
S=$(agent-browser session id --scope worktree --prefix ext)
agent-browser --session "$S" --args "--load-extension=$DIST,--disable-extensions-except=$DIST" open about:blank
PORT=$(agent-browser --session "$S" get cdp-url | sed 's|.*127.0.0.1:\([0-9]*\)/.*|\1|')

node ~/.handbook/parts/testing/skills/manual-test/scripts/cdp.mjs $PORT extid "$DIST"      # EXT_ID=... , read back from the browser
node ~/.handbook/parts/testing/skills/manual-test/scripts/cdp.mjs $PORT action $EXT_ID     # real toolbar click; prints the popup's targetId
```

Every step verified working headless against agent-browser's Chrome 152. Never recompute an extension id locally: a manifest that pins a `key` gets an id derived from that key, one without gets a hash of its absolute dist path, so any formula is wrong half the time.

Measured on agent-browser 0.42.0 with Chrome for Testing 157, 2026-11-25:

- **`--extension <path>` launches Chrome headed.** Its command line held no `--headless` and Chrome for Testing became the frontmost app. `--args "--load-extension=<a>,<b>"` stays headless, and the commas inside the value keep several extensions in the one flag. The `AGENT_BROWSER_EXTENSIONS` variable and the config `extensions` key were not measured.
- **A second Chrome profile comes from `Local State`, not from a relaunch.** Launch with `--profile <data dir>` so the data folder is yours to edit. Create each profile with one launch that carries `--profile-directory=<folder>`, close, set `profile.last_active_profiles` in `<data dir>/Local State` to the folders, then launch: every listed profile opens with the loaded extensions. A second run of the binary on the same data folder exits with `Failed to create a ProcessSingleton`, since headless Chrome takes no hand-off.
- **`Target.createTarget` refuses a profile's `browserContextId`** with `Failed to find browser context with id`. Open a page in a profile with `chrome.tabs.create` from one of its extension workers, and tell the profiles apart by `#profile_path` on `chrome://version`.
- **`Extensions.triggerAction` takes a `tab` target of that profile**, from `Target.getTargets` with `filter: [{ type: "tab" }]`; a `page` target answers `Action can only be triggered on a tab target`.
- **`chrome.runtime.reload()` leaves an extension loaded with `--load-extension` unloaded** in the profile that called it: its worker and its toolbar action are gone.
- **A window frame must sit at least half inside the headless screen**, or `chrome.windows.update` answers `Bounds must be at least 50% within visible screen space`.
- **A profile closes with its last window.** Its extension workers and their native messaging hosts stop with it.

`cdp.mjs` carries `targets`, `extid` and `action`; its `open`, `eval`, `click`, `type` and `shot` commands predate agent-browser and are the slower way to do what `agent-browser` now does. Reach for it only for the extension work above.

## Teardown

```bash
agent-browser --session "$S" close     # this session's browser
agent-browser session list             # what is still up, machine-wide
```

Close only your own session. `close --all` takes down every agent's browser on the machine. An idle daemon exits on its own after an hour; that is not a substitute for closing.

The app or server under test is the project's own business — read its `CLAUDE.md` or `AGENTS.md` for how to start it, give it its own port, and stop it in the teardown.

## Gotchas, measured here

- **Refs go stale on every page change.** `@e1` is assigned fresh by each `snapshot`. Re-snapshot after any click that navigates, submits or re-renders, or the next command acts on the wrong element.
- **`batch` takes command strings, not JSON arrays, as arguments.** `batch "fill @e5 x" "click @e3"` works; `batch '["fill","@e5","x"]'` fails with `Unknown command: [fill,@e5,x]`. The JSON form is stdin only, with `--json`.
- **A rendered table is often not a `<table>`.** `find first "table tbody tr" click` found nothing on a div-grid list that looks exactly like a table. Snapshot first and click a ref or a row's text.
- **`readyState === "complete"` is not hydrated.** A click on a client-side-routed link right after load can land before the framework attached its handlers, and nothing happens — no error, no navigation. `wait --load networkidle`, or `wait --text` on something that only exists once mounted.
- **A full page load loses in-memory state.** An app that keeps a key or session only in memory bounces to its lock screen when you navigate by URL. Click its own links so routing stays client-side, or use `--restore`.
- **Find the element, do not infer it.** `input.name` falls back to nothing when the attribute is absent, so a probe like `i.name || i.type` quietly reports the *type* as a name and the selector built from it matches nothing. Read the attributes you are about to select on, then select.
- **`keyboard type` sends no `keydown`.** Measured on agent-browser 0.40.0, 2026-11-02: `keyboard type -` fired `beforeinput` (`insertText`, data `-`) and `input` with no `keydown`, the way a soft keyboard often types; `press -` fired `keydown` with `key` `-`. A handler on `keydown` sees only `press`: drive both when a behaviour must hold for either, and `keyboard inserttext` for a whole pasted string.
- **`element.click()` from page JavaScript moves no focus.** Monaco keeps text focus and skips an outside value change, a toast action and a diff-gutter glyph stay unpressed. Drive a button with a real pointer click: `click` on a ref, or `mouse move`, `mouse down`, `mouse up`.
- **An HTML5 drag lands only when the pointer moves over the target before the release.** `dragover` fires on a timer, so move in a few small steps with short waits over the drop target, then `mouse up`; a release right after the last move drops nothing and no error says so. `agent-browser mouse` and `drag` never start a native drag; a CDP `Input.dispatchDragEvent` script does.
- **A served tree restarts under you.** A nodemon service answers nothing for about 15 s after a developer's save, and Vite reloads the page when a change lands. Wait for several good answers in a row before you seed, and re-run a case that fell in that window before you count it.
- **Read Monaco through `.view-line` text, not `innerText`.** Its spaces are `U+00A0`, and only the visible lines are in the DOM; press Meta+ArrowDown to reach the end. A hidden selector such as `.monaco-editor .native-edit-context` never becomes visible, so `wait` on it runs out the whole timeout: focus it by script instead.
- **Stop a recorder attached to the browser before you close the browser**, or its stop hangs with no output file; one recorder per debugging port, and the port named in the brief.
- **The color scheme and reduced motion are launch flags, before `open`.** `--color-scheme dark` on the launch, or `set media dark` on the session; `media dark` alone answers `Unknown command` and every screenshot silently comes out in the machine's scheme, dark on a headless Mac. Reduced motion is a Chrome flag, `--args "--force-prefers-reduced-motion"`, quoted as one argument: zsh does not word-split a parameter, so the flag passed through a shell function's argument reached agent-browser as one word and answered `Unknown command`. Read `matchMedia('(prefers-color-scheme: dark)').matches` or `matchMedia('(prefers-reduced-motion: reduce)').matches` back before you trust either.
- **`eval` prints a JSON string that can be double-encoded.** Parse the output once, and again when the first parse gives a string. The browser writes `oklch()` values without trailing zeros, so compare colors numerically, never as text.
- **`elementFromPoint` answers `null` for a point outside the viewport.** `scrollIntoView` the element inside the same `eval` before you probe what paints on top.
- **A transitioned value read right after `hover` is still at its start.** `wait` the duration plus a margin, then read `translate` or `background`.
- **`Failed to read: Resource temporarily unavailable (os error 35)` is the CLI's 30 s read limit, not a crash.** agent-browser 0.42.0 to 0.45.0 waits at most 30 s for any command that carries no `timeout` (`a11y`, `eval`, `click`), and no flag or env var raises it ([connection.rs](https://github.com/vercel-labs/agent-browser/blob/v0.42.0/cli/src/connection.rs#L1321-L1338), [#2581](https://github.com/vercel-labs/agent-browser/issues/2581)). Split a long `eval` into short calls. `a11y` with an `<iframe sandbox="">` open failed this way every time on 2026-12-02, with `-s` too, since it visits every frame first and has no option to skip one: audit with the frame closed, and name what is inside it unaudited.
- **`set device` emulates the screen, not the pointer.** After `set device "iPhone 12"` the viewport was 390 wide and `matchMedia('(pointer: coarse)').matches` still false. `Emulation.setEmulatedMedia` features cover `prefers-*` only. A coarse pointer takes CDP on the page target (`<cdp http>/json`, Node's global `WebSocket`): `Emulation.setDeviceMetricsOverride { mobile: true }`, `Emulation.setTouchEmulationEnabled { enabled: true }`, then `Page.reload`, with the socket kept open through the read, since the override ends with the connection.
- **A relative `screenshot` path resolves against the directory the session's daemon started in, not the shell's.** From another directory it fails with `Failed to save screenshot to <path>: No such file or directory (os error 2)`. Pass an absolute path.
- **`getComputedStyle().fontFamily` names the stack, not the font that drew the text.** Ask Chrome over CDP on the page target: `CSS.getPlatformFontsForNode` after `document.fonts.ready` returns each font that drew the node's text, with `glyphCount` and `isCustomFont`; a glyph count equal to the character count means no glyph fell back. To see the fallback, `Network.setCacheDisabled` and `Network.setBlockedURLs` on the font file, then `Page.reload`.
- **A computed shorthand is not the declared one.** `transition` drops a `0s` duration (reduced motion reads `background cubic-bezier(…)`), a flex item's `inline-flex` computes to `flex`, and a `select` computes `line-height: normal` whatever its `font` says. Read the longhand (`transitionDuration`) or accept the computed form.
- **`form.checkValidity()` in a probe fires `invalid` events.** A page that reacts to `invalid` (a picker opening its panel) changes state under the read. Read `form.matches(':invalid')` or each control's `validity.valid`, which fire nothing.
- **`element.click()` on a trigger whose popover is open closes it.** A probe that reopens a panel reads the open state first, or the next step taps the page where a row used to be.
- **Touch adjustment snaps a tap onto the nearest row.** Under CDP touch emulation, a tap on a 2px gap between rows or on a sheet's 12px padding hit the adjacent `label`; a point inside a padding area cannot be tapped in isolation.
- **A `dialog` shown with `showPopover()` focuses its first focusable option itself**, before the `toggle` event; and Chrome 156 fires `toggle` on a `dialog` opened with `showModal()` too, so a handler written for the popover path runs on the modal path.
- **`agent-browser click` refuses an element covered by an open popover** (`Element … is covered by <label …>`): close the panel before clicking the next trigger.
- **Chrome fires `pointercancel` 20px into a touch swipe that starts inside a scroll container, even one that cannot scroll that way** (`scrollTop` 0, finger moving down); `touchmove` keeps firing, and `preventDefault()` on a non-passive `touchmove` listener keeps the gesture. A drag that must start over scrollable content rides touch events. With `touch-action: none` on the list the pointer stream survives, and the list no longer scrolls.
- **A dialog call log catches a probe that opens the wrong way.** A programmatic `button.click()` on a `button[popovertarget]` whose script handler returned early opened the dialog as a plain popover, not through `showModal()`, and the next read looked like a reopen that never happened. Patch `HTMLDialogElement.prototype.showModal` and `close` to push to a `window.__log` with `new Error().stack` before the sequence, and dump the log with the read.
- **`press Escape` leaves the page tab hidden, and a hidden tab paints no frame**: no `requestAnimationFrame`, a running transition stuck at `currentTime` 0, an empty `Page.startScreencast`, and no later command brings it back. Close a popover or a dialog with an eval (`hidePopover()`, `close()`) instead, or send `Page.bringToFront` over CDP before a read that needs frames; `scripts/frames.mjs` of the `ui-check` skill does, and its `look.capture` finishes running transitions before it reads.

- **A focused `::scroll-button` shows up only as its scroller.** Measured in Chrome of agent-browser, 2026-11-02: Tab onto a chevron leaves `document.activeElement` on the scroll box with `:focus` and `:focus-visible` false, and `Accessibility.getFullAXTree` marks only the page focused. Read the stop that way, and its look from a screenshot. A ring on an element drawn through `mask-image` never shows: the mask clips the outline.
- **Never run a browser's binary to read its version.** `/Applications/Safari.app/Contents/MacOS/Safari --version` launches Safari and hangs the shell. Read `CFBundleShortVersionString` with `/usr/libexec/PlistBuddy` from the app's `Info.plist`.
- **Playwright's Firefox does not start on this Mac** (`Could not find profile folder.`); its WebKit runs headless once `TMPDIR` points at the scratchpad. Run Gecko through the `ui-check` skill's `engines/engines.mjs`, which drives an installed Firefox fork and sets the window so the viewport is the size asked.
- **A module imported from a geckodriver script does not get the page's import map.** Measured in Zen 1.23.4b over geckodriver 0.37.1, 2026-11-02: an `executeScript` running `import()` on a page module whose bare specifiers the page's import map scopes failed with `The specifier “@maskito/core” was a bare specifier, but was not remapped to anything`, while the page's own modules loaded; the same `import()` resolved in Chrome over CDP and in WebKit over Playwright. Append a `<script type="module">` to the page instead, which resolves through the import map, and wait for the element it makes.
- **`agent-browser errors` prints a bare `✗` per error, without its text.** Measured on agent-browser 0.40.0, 2026-11-02: after a thrown error and a rejected promise, `errors` printed a `✗` line for each, and `errors --json` carried their messages under `data.errors[].text`. Read `errors --json`, and prove the read with an error thrown on purpose.
- **Zen's headless window follows the system's colour scheme.** Measured 2026-11-04, Zen 1.24b on a Mac set to dark: `matchMedia('(prefers-color-scheme: dark)').matches` read true with no flag, and geckodriver has no media emulation. Read the scheme before you judge a colour, and take the value for that scheme.
- **A held CDP touch never sets `:active`.** Measured 2026-11-04, Chrome 156 headless over `connectOverCDP`: a `touchStart` held 400ms left a row's pressed fill unset, while a tap still clicked it. `Input.dispatchMouseEvent` with `mousePressed` under `Emulation.setTouchEmulationEnabled` sets `:active` while `(pointer: coarse)` still matches, so it stands in for a press on a phone.
- **Playwright refuses to click an element under `pointer-events: none`.** Click its coordinates instead.
- **Playwright's `isVisible()` ignores opacity, and its click waits for a box that never stops moving.** Measured on Playwright 1.65.2, 2026-12-11: a panel at opacity 0 mid-fade read visible, so a screenshot taken on it showed a half-drawn page; wait until `el.getAnimations()` has settled. A click on an element under a running scroll-driven animation (`animation-timeline: scroll()`) timed out on the "stable" check: click it through `evaluate`.
- **A `dialog`'s `close` event comes after its `open` attribute is removed.** A read of where the focus went, taken when `[open]` disappears, runs before the page's `close` handler has moved it: wait for the `close` event.
- **Never name a probe's own value `closed` on `window`, or `path` in zsh.** `window.closed` is a built-in boolean, so a probe function by that name is never called; zsh's `path` is the `PATH` array, so a loop variable by that name empties `PATH`.
