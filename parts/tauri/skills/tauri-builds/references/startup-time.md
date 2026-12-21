---
type: How-To
---
# Tauri app startup time

This page is the runbook for making a Tauri 2 desktop app on macOS show its window sooner: how to measure launch-to-window, where the time goes, the changes that move it, and the changes that were measured and moved nothing. Numbers are from a git client app on an Apple Silicon Mac, macOS 26, Tauri 2.11, on 2026-09-26; the shape holds for a second Tauri app too.

## 1. Measure before you change anything

Time from process spawn to the window being onscreen, with the window's own id. Spawn the binary inside the `.app` directly: its stderr then reaches you, and Launch Services adds nothing. Poll `CGWindowListCopyWindowInfo` for a layer-0 window of that pid taller than a menu bar; the window is *created* when it first lists, and *shown* when `kCGWindowIsOnscreen` is true.

```swift
// launchtime.swift — swiftc -O launchtime.swift -o launchtime; ./launchtime /path/to/app.app/Contents/MacOS/app
import Cocoa
let p = Process(); p.executableURL = URL(fileURLWithPath: CommandLine.arguments[1])
let err = Pipe(); p.standardError = err; p.standardOutput = err
let start = Date(); try! p.run()
var created: Int? = nil; var shown: Int? = nil
while Date().timeIntervalSince(start) < 20 {
    let list = CGWindowListCopyWindowInfo([.optionAll, .excludeDesktopElements], kCGNullWindowID) as! [[String: Any]]
    let mine = list.filter { ($0[kCGWindowOwnerPID as String] as? Int32) == p.processIdentifier
        && (($0[kCGWindowLayer as String] as? Int) ?? 1) == 0
        && (($0[kCGWindowBounds as String] as? [String: Any])?["Height"] as? Int ?? 0) > 100 }
    let ms = Int(Date().timeIntervalSince(start) * 1000)
    if created == nil, !mine.isEmpty { created = ms }
    if shown == nil, mine.contains(where: { ($0[kCGWindowIsOnscreen as String] as? Bool) == true }) { shown = ms; break }
    usleep(10000)
}
print("window created at \(created.map(String.init) ?? "never") ms, onscreen at \(shown.map(String.init) ?? "never") ms")
sleep(1); p.terminate(); p.waitUntilExit()
print(String(data: err.fileHandleForReading.readDataToEndOfFile(), encoding: .utf8) ?? "")
```

Run it a few times and read the warm runs; the first launch after a build is 300–500 ms slower from disk cache alone. To see the first frame the user sees, call `screencapture -x -l <window id>` the instant `kCGWindowIsOnscreen` turns true.

**Check the first result against the backstop.** A window that lands at 3.3 s on every run is not slow; it is the 3-second show-anyway thread in `setup`, and the frontend never called the show command.

## 2. Put marks on both sides

A timeline needs one clock. Keep a `static OnceLock<Instant>` set at the top of `main`, and an `eprintln!` helper printing milliseconds since it. Mark: `run()` entry, a plugin `setup` hook (plugins initialise before the window is built), the app's own `setup` begin and end, `on_page_load` Started and Finished, the first command the frontend calls, and the show command.

For the webview, add a temporary `js_mark(what, at)` command and call it from an inline `<script>` in the head of `index.html` through `window.__TAURI_INTERNALS__.invoke` (this runs before any bundle), from a Rollup `banner` on the bundle (its first statement), and from the frontend's mount and effects. The `at` is `performance.now()`; the head mark ties the webview clock to the Rust one.

A fast rebuild loop while measuring: `bun run build`, then in `src-tauri/` a release build of the Rust binary with `--features tauri/custom-protocol`, then copy `target/release/<app>` over `target/release/bundle/macos/<app>.app/Contents/MacOS/<app>`. The feature flag is what `tauri build` sets; without it the binary loads `devUrl` and the page never starts.

## 3. Where a launch goes

| Phase | ms | Owner |
| --- | --- | --- |
| spawn to `run()` (exec, dyld) | ~50 | macOS |
| `run()` to plugin init (app, ACL, tao event loop) | ~75 | Tauri |
| plugin init to `setup` (NSWindow + WKWebView built) | ~150 | Tauri, WebKit |
| `setup` end to page Started (WebContent process spawn) | ~55 | WebKit |
| WebKit's first style, layout and paint | ~65 | WebKit |
| script fetch and parse | ~15 | app |
| bundle top-level evaluation | ~8 | app |
| React mount of the placeholder | ~6 | app |
| boot commands (state, settings, refs, status, history) | ~15 | app |
| first full render of the tree | ~40 | app |
| show command to onscreen | ~10 | Tauri |

About 400 ms of a 450 ms launch is platform. The 65 ms first-render stall happens at WebKit's first rendering opportunity after the load event and has the same length with the stylesheet stripped, with the script in head or at body end, and with the window visible from the start.

## 4. The changes that move it

**Show on the first paint without waiting for a frame.** With `visible: false` in `tauri.conf.json`, the frontend calls a show command once its first real render has committed, and a thread in `setup` shows the window after 3 s as a backstop. Never wrap that call in `requestAnimationFrame`: a hidden WKWebView never produces a frame, so the callback waits for the backstop. Call it straight from the promise that resolves when the data is in: in `onMount`, or after the app's boot call.

**Move the app's own load off the path.** Work in `setup` runs on the main thread after the window exists and before the event loop starts, so every millisecond there delays the page start one for one. Spawn it on a thread before `tauri::Builder` and join in `setup`:

```rust
let context = tauri::generate_context!();
let dir = dirs::data_dir().expect("data dir").join(&context.config().identifier); // what app_data_dir() answers
let loading = std::thread::spawn(move || App::load(&dir));
tauri::Builder::default()
    .setup(|app| {
        let shared = Arc::new(loading.join().expect("load thread")?);
        ...
    })
    .run(context)
```

In the git client the load spawns a login shell to find `git` (~35 ms); `setup` went from 44 ms to 2 ms.

**Never wait for an interactive login shell before the builder.** `$SHELL -ilc` reads the person's `.zshrc`, which took 1.46 s of a harness manager app's 1.9 s start on 2026-12-21. Start the read on a thread in a `LazyLock`, and pass its `PATH` to each tool with `Command::env("PATH", …)`, which Rust also searches for the program. A tool run then waits for the read only when it needs it. Never call `std::env::set_var` once Tauri has started threads. That app went from 1.9 s to about 380 ms.

**Count the processes the boot commands spawn.** Put a logging `git` first on the `PATH` the app gets. The harness manager app's boot ran its version check's `git status` once for every scope view it built, 121 to 272 runs back to back at about 20 ms each. That check is now computed only for a view that reads it, and the boot runs 31.

## 5. Measured and moved nothing

Each of these was built and timed over warm launches. Total launch-to-window stayed within noise of 450 ms. Do not repeat them.

- **Bundle as a classic script instead of an ES module.** JSC compiles a module body eagerly, ~70 ms before its first statement; a classic script parses lazily and reaches its first statement in 15 ms, then pays the same ~70 ms compiling functions on their first call.
- **Inlining the stylesheet**, **lazy chunks for dialogs, toasts and the mock** (720 KB to 610 KB of static JS), and **asset compression off** (`tauri` without the `compression` feature).
- **Collapsing the boot's IPC rounds** and setting the booted flag last. The commands themselves take ~10 ms; the round trips are not the cost.
- **`visible: true` from the start.** Identical JS timings, so a hidden webview is not throttled.
- **`[WKProcessPool _warmInitialProcess]` at the top of `run()`.** 100 ms synchronous on the main thread, and the page still started 55 ms after `setup`.

## 6. Gotchas

- A `<script type="module">` and every module after it wait for the whole bundle to compile: a 98-byte module placed before a 720 KB one ran at the same 85 ms. A classic script ahead of the bundle runs at 4 ms.
- `import.meta` is a syntax error in a classic script and shows as a page that never runs any script, with no error anywhere.
- `page Finished` from `on_page_load` is the `load` event; with module scripts it fires before they execute.
- React 19's scheduler task for the first render runs after WebKit's rendering update; a `setTimeout(0)` queued before it runs first. A gap between `render()` and the first component render is WebKit, not React.
