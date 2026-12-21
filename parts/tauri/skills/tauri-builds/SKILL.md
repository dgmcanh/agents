---
name: tauri-builds
description: >-
  Build a Tauri desktop app: skip the bundle when nothing needs it, and make the window show sooner on macOS
  (`references/startup-time.md`). Load it before a `tauri build`, and on "the app starts slowly" or "the window
  takes long to show". Not for the Rust build's `target/` and the disk (the Rust build skill), or for driving the
  app in a test (the manual test run).
---

# Tauri desktop app builds

A Tauri app is a Rust build first: the Rust build skill owns where it runs, its `target/` and its cleanup. This skill holds only what Tauri adds.

- **`tauri build --no-bundle`** when nothing needs the `.app` or the installer. A bundle is a full copy of the binary and its assets under `target/<profile>/bundle/`.
- **Startup time on macOS**: [references/startup-time.md](references/startup-time.md) measures launch-to-window, says where the time goes, and lists the changes that moved it and the ones that did not.
