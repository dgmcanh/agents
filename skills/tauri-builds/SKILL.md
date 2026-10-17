---
name: tauri-builds
description: >-
  Build a Rust or Tauri app without filling the disk — where a build may run,
  what a worktree or a scratch tree keeps, what a frozen build keeps, and how to
  clean up after an item. Load it before you build a Rust or Tauri tree in a
  worktree, a scratch folder or a board item folder, before you freeze a build
  for testers, when a crew starts parallel lanes on a Rust app, and when the
  user says "disk is full", "we generate so much data", "clean up the build
  output", "cargo target is huge", "free disk" or "tauri build takes too much
  space". Not for driving a Tauri app in a test (the `manual-test` skill,
  `references/tauri-app.md`) and not for Tauri startup time
  (`docs/agents/tauri-startup-time.md`).
---

# Rust and Tauri builds that do not fill the disk

A cargo `target/` is the biggest thing a Rust or Tauri tree makes, and it grows without limit: nothing in cargo deletes old output, and dependency debug info is most of it.

## The cargo config

`wire.sh` links `<workspace>/.cargo/config.toml` to [assets/cargo-config.toml](assets/cargo-config.toml). Cargo reads it from every tree below the workspace root, worktrees and scratch trees included, and no repo file changes. It drops debug info for dependencies and keeps line tables for the app's own crates.

- **Never override it** in a repo's `Cargo.toml` or with `CARGO_PROFILE_DEV_DEBUG`. When you need full debug info for a debugger session, set it for that one build and `cargo clean` afterwards.
- **A workspace with its own `.cargo/config.toml`** keeps it, because `wire.sh` does not replace a real file. Copy the profile lines into it.

## Where a build runs

- **In a git worktree under `.workspace/.wt/`**, never in a board item's `artifacts/` folder. A scratch export that has to build takes `--target-dir` outside the board.
- **One `target/` per tree that builds in parallel.** A shared `CARGO_TARGET_DIR` blocks each build on cargo's directory lock and rebuilds whatever the other tree changed, so lanes lose more time than they save disk.
- **A tester or a freeze builds with `CARGO_INCREMENTAL=0`.** Incremental state only speeds up the next edit, and a frozen tree has none.
- **A tree moved to another folder needs `cargo clean` before its next build.** Build-script output under `target/` keeps the old absolute path, so tauri's build script fails with "failed to read plugin permissions" naming the old folder, and clippy and `cargo test` fail with it.
- **`tauri build --no-bundle`** when nothing needs the `.app` or the installer. A bundle is a full copy of the binary and its assets under `target/<profile>/bundle/`.

## What the board item keeps

Copy the binaries a run needs into the item's `artifacts/bin/` with `cp -c` (an APFS clone, so every copy of one build shares its blocks), and record each one's hash. Copy a binary once per item and point the run at that copy, never one copy per run folder. Never copy a `target/` onto the board. Every binary there can be rebuilt from the item's patch.

## Cleanup

- **When an item's patch is saved**, run `cargo clean` in the tree you built it in, unless the leader froze that tree for testers.
- **When a frozen build's testers are done**, the leader cleans its tree. The binaries in `artifacts/bin/` stay.
- **At a park**, the parked prompt names each tree that still holds a `target/` and why.
- **To find what is left**, run the read-only audit from the workspace root:

  ```bash
  sh "$HOME"/workspace/agents/skills/tauri-builds/scripts/stale-targets.sh
  ```

  It lists each `target/` under `.workspace/.wt/` and `.workspace/board/*/` with its size and the board item above it, with that item's status. Cargo writes `CACHEDIR.TAG` into every `target/` it owns, and the audit finds them by it. Delete only a folder that holds it, and only when its tree's item is saved or done. The source tree, its patches and `node_modules` stay unless the item is finished.
