# Driving a real browser

A check that raises a browser window takes the keyboard and the screen away from the user mid-sentence, and on a shared machine that makes the computer unusable until the check ends. Every recipe here is measured on this machine, and the frontmost app is part of what was measured.

**The rule: no window ever comes forward.** Headless is the default. Headed is for the few things headless cannot see, and even then the browser starts with no window and every tab is created in the background.

## Launch

```bash
S=.claude/skills/manual-test/scripts   # from the workspace root
$S/launch.sh --port 9333                      # headless, no extension
$S/launch.sh --port 9333 --dist /abs/path/dist   # headless, unpacked MV3 extension
$S/launch.sh --port 9333 --headed              # only for the cases in "Needs the user's screen"
```

It prints `PORT=`, `PID=`, `UDD=` (its throwaway profile) and, with `--dist`, the extension's `EXT_ID=`. Wrap it in `eval "$(launch.sh ...)"` to get those as shell variables. The id is read back from the running browser (`Extensions.getExtensions`, which reports each loaded extension's id and its dist path), never recomputed — a build whose manifest pins a `key` gets an id derived from that key and the same on every machine, and one without a key gets a hash of its absolute dist path, so any local formula is wrong half the time.

Pick a port nobody else on the machine owns; `launch.sh` refuses a port already listening. Two testers on one box means two ports and two profiles.

The browser is Chrome for Testing, installed at `~/.cache/puppeteer` (`npx -y @puppeteer/browsers install chrome@151 --path ~/.cache/puppeteer`). It is Google's supported automation build and takes `--load-extension`; branded stable Chrome ignores that flag. Never launch the user's own everyday browser — it holds their session and its windows are theirs.

The app or server under test is the project's own business — read its agent file for how to start it, give it its own port, and stop it in the teardown.

## Drive

```bash
node $S/cdp.mjs 9333 targets                                   # type, id, url per target
node $S/cdp.mjs 9333 open http://localhost:5173/login          # background tab, prints targetId
node $S/cdp.mjs 9333 open chrome-extension://$EXT_ID/src/popup/index.html
node $S/cdp.mjs 9333 eval  login 'document.title'              # target = id or URL substring
node $S/cdp.mjs 9333 click login 240 190                       # real mouse events at x,y
node $S/cdp.mjs 9333 type  login 'hunter2'                     # into the focused element
node $S/cdp.mjs 9333 close login
node $S/cdp.mjs 9333 extid /abs/path/dist    # the id the browser actually gave this dist
node $S/cdp.mjs 9333 action $EXT_ID          # a real toolbar-icon click; prints the popup's targetId
node $S/cdp.mjs 9333 shot login out.png --width=1440   # full page at 2x; --viewport for just the fold
```

`eval` awaits a promise and returns JSON, so one `eval` covers anything the other commands do not: reading state, `fetch`, `chrome.*` from an extension page. On an extension page a plain `Runtime.evaluate` is fully privileged.

**The toolbar icon is drivable — do not ask the user to click it.** `action` goes through CDP's `Extensions.triggerAction`, which runs the extension's default action through the real toolbar model, and the popup it opens is the real popup, not the popup page opened as a tab. Measured working in headless. Two constraints, both from Chromium's own source: the `Extensions` domain answers on the browser-level session only, and `triggerAction` needs a `tab`-type target that is not an extension page — `cdp.mjs action` handles both. `chrome.action.openPopup()` evaluated in the service worker is the other way in (Chrome 127+, no gesture needed) and it fails while a popup is already open. `Extensions.loadUnpacked` loads a rebuilt dist without relaunching the browser.

`shot` captures the whole scrollable page at `deviceScaleFactor: 2`, resizing to `--width` first and waiting for the reflow — capture straight after a resize paints the *old* layout, which reads exactly like a CSS bug. `--viewport` keeps the current size and captures only the fold.

Typing needs the element focused first — `click` its coordinates, or `eval` a `.focus()`. A framework-controlled input (React and friends) ignores a value set through the property setter; `click` then `type` goes through the real event path and sticks.

## What steals focus, measured

| Action | Frontmost app after |
| --- | --- |
| `--headless=new` launch | unchanged |
| Headed launch via `open -g -j -n` | **the browser** — `-g` and `-j` do not stop Chromium activating itself |
| Headed launch with `--no-startup-window` | unchanged |
| `Target.createTarget` with `background: true` | unchanged |
| `Target.createTarget` without it, or `PUT /json/new` | **the browser** |
| `Page.bringToFront` | **the browser** |

So: `open -g -j -n` **and** `--no-startup-window` for a headed run, and never a foreground target. `PUT /json/new` is the convenient HTTP shortcut and it is the one that raises the window — use `cdp.mjs open` instead.

Check it yourself rather than trusting a window that looks quiet: `lsappinfo info -only name $(lsappinfo front)` before and after the step.

**Headed is best-effort, headless is the guarantee.** Chromium's macOS window code activates the app with `activateIgnoringOtherApps:YES` on its show-and-activate path, and there are long-lived Chromium bugs about CDP calls raising a window even with `bringToFront` off. No flag turns activation off. The recipe above measured clean on this machine and this version; it is not a promise about the next one, so re-measure with `lsappinfo` when you go headed, and reach for headed only for something in the next section.

## Needs the user's screen

Most things people assume need a human do not — the toolbar click included. What is genuinely left:

- **The real OS clipboard.** `navigator.clipboard.writeText` is denied outright in headless ("Write permission denied") and needs a genuinely focused document when headed, so a check that reads the macOS pasteboard back needs the screen. The pasteboard is also one shared resource: two such checks at once read each other's writes.
- **A native permission prompt** (clipboard, camera, notifications). Headless draws no prompt UI, so the request is simply denied — pre-grant with CDP `Browser.grantPermissions` instead. Headed, `grantPermissions` does not suppress a first-time prompt, and a pending prompt hangs the promise behind it forever rather than rejecting.
- **A platform authenticator**: Touch ID, the passkey sheet, any native WebAuthn UI. It is browser chrome, not DOM. A virtual authenticator (`WebAuthn.addVirtualAuthenticator`) covers the whole flow except the dialog itself, and works headless.
- **Anything else the browser draws itself**: a download shelf, a print dialog, a file picker.

Batch every such step into one block, tell the user what will take the screen and for roughly how long, and ask before starting it. Never open one mid-conversation.

## Teardown

Kill by the PID that owns your port, never by a pattern that matches every browser or worker on the machine — a broad `pkill -f` takes down other people's sessions too.

```bash
kill $(pgrep -f "remote-debugging-port=9333")
lsof -nP -iTCP:9333 -sTCP:LISTEN || echo "port free"
rm -rf "$UDD"
```

Stop the app's own processes the same way, by their own port, and say in the writeup that each port came back free.

## Flags, and why each one is there

| Flag | Reason |
| --- | --- |
| `--use-mock-keychain`, `--password-store=basic` | Without them macOS raises a Keychain prompt through `SecurityAgent` on first launch, which takes focus even in headless. Measured here; both are also in puppeteer's and playwright's own default flag lists. |
| `--disable-features=MediaRouter` | Cast/DIAL discovery triggers the macOS "accept incoming network connections" dialog, which takes focus. |
| `--no-startup-window` | A startup window activates the app. Headed runs only. |
| `--user-data-dir` (throwaway) | Never touch the user's real profile, and let two testers run at once. Since Chrome 136 `--remote-debugging-port` is ignored without a non-default profile directory, so this one is not optional. |
| `--disable-backgrounding-occluded-windows`, `--disable-renderer-backgrounding`, `--disable-background-timer-throttling` | A background tab is throttled, which stretches or stalls anything on a timer. |
| `--no-first-run`, `--no-default-browser-check` | First-run UI and a default-browser prompt. |

## Gotchas

- **A background target is not loaded when `createTarget` returns.** A click on an empty document silently does nothing and the check quietly passes or fails for the wrong reason. `cdp.mjs` waits for `document.readyState === "complete"`; a hand-rolled driver has to as well.
- **`readyState === "complete"` is not hydrated.** A click on a client-side-routed link right after load can land before the framework has attached its handlers, and nothing happens — no error, no navigation. Assert on the state you expect (`location.pathname`, a node that only exists once mounted) and click again rather than reading the first miss as a broken link.
- **A full page load loses in-memory state.** An app that keeps a key or session only in memory bounces to its lock screen when you navigate by setting `location.href`. Click its own links so routing stays client-side.
- **An MV3 service worker idles out** after ~30s and leaves `/json/list`. Nothing wakes it until an event arrives; a `chrome.runtime.sendMessage` from the extension's own page does, even a message its router rejects.
- **Extensions load in headless.** `--headless=new` runs an unpacked MV3 extension, its service worker and its popup page. Verify the extension is really there before reading anything into a failure.
- **Find the element, do not infer it.** `input.name` falls back to nothing when the attribute is absent, so a probe like `i.name || i.type` quietly reports the *type* as a name and the selector built from it matches nothing. Read the attributes you are about to select on, then select.
- **A missing extension looks like a broken URL.** `chrome-extension://<id>/...` answers `ERR_BLOCKED_BY_CLIENT` or `ERR_FILE_NOT_FOUND` when the id belongs to nothing, which reads as a page bug rather than a load that never happened.
