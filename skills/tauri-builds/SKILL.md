---
name: tauri-builds
description: "Build a Rust or Tauri app without filling the disk — where a build may run, what a worktree or a scratch tree keeps, what a frozen build keeps, and how to clean up after an item. Load it before you build a Rust or Tauri tree in a worktree, a scratch folder or a board item folder, before you freeze a build for testers, when a crew starts parallel lanes on a Rust app, and when the user says \"disk is full\", \"we generate so much data\", \"clean up the build output\", \"cargo target is huge\", \"free disk\" or \"tauri build takes too much space\". Not for driving a Tauri app in a test (the `manual-test` skill, `references/tauri-app.md`) and not for Tauri startup time (`docs/agents/tauri-startup-time.md`)."
---

# Rust and Tauri builds that do not fill the disk

A cargo `target/` is the biggest thing a Rust or Tauri tree makes. Measured on prok and magit in 2026-10: a debug `target/` reached 13–23 GB per tree, and `target/debug/deps` alone was 14 GB of a 20 GB target. One crew run with a worktree per lane, plus architect scratch trees on the board, filled about 390 GB. Nothing in cargo deletes old output on its own: every profile, feature set and patch round adds artifacts until somebody cleans.

## The cargo config

`wire.sh` links `<workspace>/.cargo/config.toml` to [cargo-config.toml](cargo-config.toml). Cargo reads it from every tree below the workspace root, worktrees and scratch trees included, and no repo file changes. It drops debug info for dependencies and keeps line tables for the app's own crates. A fresh `cargo test --workspace --no-run` of prok then took 4.0 GB.

- **Never override it** in a repo's `Cargo.toml` or with `CARGO_PROFILE_DEV_DEBUG`. When you need full debug info for a debugger session, set it for that one build and `cargo clean` afterwards.
- **A workspace with its own `.cargo/config.toml`** keeps it, because `wire.sh` does not replace a real file. Copy the profile lines into it.

## Where a build runs

- **In a git worktree under the workspace's worktree folder**, never in a board item's `evidence/` or `work/` folder. A scratch export that has to build takes `--target-dir` outside the board.
- **One `target/` per tree that builds in parallel.** A shared `CARGO_TARGET_DIR` blocks each build on cargo's directory lock and rebuilds whatever the other tree changed, so lanes lose more time than they save disk.
- **A tester or a freeze builds with `CARGO_INCREMENTAL=0`.** Incremental state only speeds up the next edit, and a frozen tree has none. It was 3.5 GB in a grown prok target.
- **`tauri build --no-bundle`** when nothing needs the `.app` or the installer. A bundle is a full copy of the binary and its assets under `target/<profile>/bundle/`.

## What the board item keeps

Copy the binaries a run needs into the item's `work/bin/` with `cp -c` (an APFS clone, so every copy of one build shares its blocks), and record each one's hash. Copy a binary once per item and point the run at that copy, never one copy per run folder. The prok board held 16.1 GB of byte-identical copies of the same debug `prok-app`. Never copy a `target/` onto the board. Every binary there can be rebuilt from the item's patch.

## Cleanup

- **When an item's patch is saved**, run `cargo clean` in the tree you built it in, unless the leader froze that tree for testers.
- **When a frozen build's testers are done**, the leader cleans its tree. The binaries in `work/bin/` stay.
- **At a park**, the parked prompt names each tree that still holds a `target/` and why.
- **To find what is left**, check each tree's `target/` against its item:

  ```bash
  find <worktree folder> <board item folders> -name CACHEDIR.TAG -path '*/target/*' -exec dirname {} \; | xargs du -sh | sort -h
  ```

  Cargo writes `CACHEDIR.TAG` into every `target/` it owns. Delete only a folder that holds it, and only when its tree's item is saved or done. The source tree, its patches and `node_modules` stay unless the item is finished.
