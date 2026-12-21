---
name: tauri-builds
description: >-
  Build a Tauri desktop app and drive it in a test: skip the bundle when nothing needs it, make the window show
  sooner on macOS (`references/startup-time.md`), and check its webview through a drive socket
  (`references/tauri-app.md`). Load it before a `tauri build`, before a check inside a Tauri app's webview, and on
  "the app starts slowly" or "the window takes long to show". Not for the Rust build's `target/` and the disk (the
  Rust build skill).
---

# Tauri desktop app builds

A Tauri app is a Rust build first: the Rust build skill owns where it runs, its `target/` and its cleanup. This skill holds only what Tauri adds.

- **`tauri build --no-bundle`** when nothing needs the `.app` or the installer. A bundle is a full copy of the binary and its assets under `target/<profile>/bundle/`.
- **Startup time on macOS**: [references/startup-time.md](references/startup-time.md) measures launch-to-window, says where the time goes, and lists the changes that moved it and the ones that did not.
- **A check inside the webview**: [references/tauri-app.md](references/tauri-app.md) wires the drive socket, runs specs on the real WKWebView with no pointer and no focus steal, checks the look without the app, and names what still needs the pointer.
