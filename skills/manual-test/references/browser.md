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

**Headless is the default and it is the guarantee.** Measured on this machine: `agent-browser open` left the frontmost app unchanged (`lsappinfo info -only name $(lsappinfo front)` before and after). `--headed` raises a real window and was not measured — treat it the way the shared rules treat any screen grab: batch the steps, say what will take the screen and for how long, and ask first.

## Keep the login instead of repeating it

```bash
agent-browser --session "$S" --restore --restore-check-text "Dashboard" open http://localhost:5173
```

`--restore` auto-saves and reloads cookies and `localStorage` under the session key, so a logged-in session survives `close`. Verified against the admin portal: the token lives in `localStorage`, and a reopened session landed on the app rather than the login form. `--restore-check-text` (or `--restore-check-url`, `--restore-check-fn`) makes a stale restore fail loudly instead of leaving you on a login page you then read as a bug.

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

agent-browser has no extension commands. Load the extension at launch, then attach `scripts/cdp.mjs` to the same browser for what only CDP can do: reading back the id the browser gave a dist, and a real toolbar-icon click.

```bash
S=$(agent-browser session id --scope worktree --prefix ext)
agent-browser --session "$S" --args "--load-extension=$DIST,--disable-extensions-except=$DIST" open about:blank
PORT=$(agent-browser --session "$S" get cdp-url | sed 's|.*127.0.0.1:\([0-9]*\)/.*|\1|')

node scripts/cdp.mjs $PORT extid "$DIST"      # EXT_ID=... , read back from the browser
node scripts/cdp.mjs $PORT action $EXT_ID     # real toolbar click; prints the popup's targetId
```

Every step verified working headless against agent-browser's Chrome 152. Never recompute an extension id locally: a manifest that pins a `key` gets an id derived from that key, one without gets a hash of its absolute dist path, so any formula is wrong half the time.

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
- **`element.click()` from page JavaScript moves no focus.** Monaco keeps text focus and skips an outside value change, a toast action and a diff-gutter glyph stay unpressed. Drive a button with a real pointer click: `click` on a ref, or `mouse move`, `mouse down`, `mouse up`.
- **An HTML5 drag lands only when the pointer moves over the target before the release.** `dragover` fires on a timer, so move in a few small steps with short waits over the drop target, then `mouse up`; a release right after the last move drops nothing and no error says so. `agent-browser mouse` and `drag` never start a native drag; a CDP `Input.dispatchDragEvent` script does.
- **A served tree restarts under you.** A nodemon service answers nothing for about 15 s after a developer's save, and Vite reloads the page when a change lands. Wait for several good answers in a row before you seed, and re-run a case that fell in that window before you count it.
- **Read Monaco through `.view-line` text, not `innerText`.** Its spaces are `U+00A0`, and only the visible lines are in the DOM; press Meta+ArrowDown to reach the end. A hidden selector such as `.monaco-editor .native-edit-context` never becomes visible, so `wait` on it runs out the whole timeout: focus it by script instead.
- **Stop a recorder attached to the browser before you close the browser**, or its stop hangs with no output file; one recorder per debugging port, and the port named in the brief.
- **The color scheme and reduced motion are launch flags, before `open`.** `--color-scheme dark` on the launch, or `set media dark` on the session; `media dark` alone answers `Unknown command` and every screenshot silently comes out in the machine's scheme, dark on a headless Mac. Reduced motion is a Chrome flag, `--args "--force-prefers-reduced-motion"`, quoted as one argument: zsh does not word-split a parameter, so the flag passed through a shell function's argument reached agent-browser as one word and answered `Unknown command`. Read `matchMedia('(prefers-color-scheme: dark)').matches` or `matchMedia('(prefers-reduced-motion: reduce)').matches` back before you trust either.
- **`eval` prints a JSON string that can be double-encoded.** Parse the output once, and again when the first parse gives a string. The browser writes `oklch()` values without trailing zeros, so compare colors numerically, never as text.
- **`elementFromPoint` answers `null` for a point outside the viewport.** `scrollIntoView` the element inside the same `eval` before you probe what paints on top.
- **A transitioned value read right after `hover` is still at its start.** `wait` the duration plus a margin, then read `translate` or `background`.
- **`set device` emulates the screen, not the pointer.** After `set device "iPhone 12"` the viewport was 390 wide and `matchMedia('(pointer: coarse)').matches` still false. `Emulation.setEmulatedMedia` features cover `prefers-*` only. A coarse pointer takes CDP on the page target (`<cdp http>/json`, Node's global `WebSocket`): `Emulation.setDeviceMetricsOverride { mobile: true }`, `Emulation.setTouchEmulationEnabled { enabled: true }`, then `Page.reload`, with the socket kept open through the read, since the override ends with the connection.
- **A relative `screenshot` path resolves against the directory the session's daemon started in, not the shell's.** From another directory it fails with `Failed to save screenshot to <path>: No such file or directory (os error 2)`. Pass an absolute path.
- **`getComputedStyle().fontFamily` names the stack, not the font that drew the text.** Ask Chrome over CDP on the page target: `CSS.getPlatformFontsForNode` after `document.fonts.ready` returns each font that drew the node's text, with `glyphCount` and `isCustomFont`; a glyph count equal to the character count means no glyph fell back. To see the fallback, `Network.setCacheDisabled` and `Network.setBlockedURLs` on the font file, then `Page.reload`.
- **A computed shorthand is not the declared one.** `transition` drops a `0s` duration (reduced motion reads `background cubic-bezier(…)`), a flex item's `inline-flex` computes to `flex`, and a `select` computes `line-height: normal` whatever its `font` says. Read the longhand (`transitionDuration`) or accept the computed form.
- **`form.checkValidity()` in a probe fires `invalid` events.** A page that reacts to `invalid` (a picker opening its panel) changes state under the read. Read `form.matches(':invalid')` or each control's `validity.valid`, which fire nothing.
- **`element.click()` on a trigger whose popover is open closes it.** A probe that reopens a panel reads the open state first, or the next step taps the page where a row used to be.
- **Touch adjustment snaps a tap onto the nearest row.** Under CDP touch emulation, a tap on a 2px gap between rows or on a sheet's 12px padding hit the adjacent `label`; a point inside a padding area cannot be tapped in isolation.
- **A `dialog` shown with `showPopover()` focuses its first focusable option itself**, before the `toggle` event; and Chrome 156 fires `toggle` on a `dialog` opened with `showModal()` too, so a handler written for the popover path runs on the modal path.
- **`agent-browser click` refuses an element covered by an open popover** (`Element … is covered by <label …>`): close the panel before clicking the next trigger.
- **Chrome fires `pointercancel` 20px into a touch swipe that starts inside a scroll container, even one that cannot scroll that way** (`scrollTop` 0, finger moving down); `touchmove` keeps firing, and `preventDefault()` on a non-passive `touchmove` listener keeps the gesture. A drag that must start over scrollable content rides touch events. Measured under CDP touch emulation on the august picker sheet, 2026-10-31: with the list `touch-action: auto` the stream was `pointerdown, pointermove, pointercancel, touchmove…`; with `none` the pointer stream survived and the list no longer scrolled.
- **A dialog call log catches a probe that opens the wrong way.** A programmatic `button.click()` on a `button[popovertarget]` whose script handler returned early opened the dialog as a plain popover, not through `showModal()`, and the next read looked like a reopen that never happened. Patch `HTMLDialogElement.prototype.showModal` and `close` to push to a `window.__log` with `new Error().stack` before the sequence, and dump the log with the read.
