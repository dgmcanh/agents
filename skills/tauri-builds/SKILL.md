---
name: tauri-builds
description: >-
  Build a Rust or Tauri app without filling the disk — where a build may run,
  what a worktree or a scratch tree keeps, what a frozen build keeps, and how to
  clean up after an item. Load it before you build a Rust or Tauri tree in a
  worktree, a scratch folder or a board item folder, before you freeze a build
  for a tester, and when the
  user says "disk is full", "we generate so much data", "clean up the build
  output", "cargo target is huge", "free disk" or "tauri build takes too much
  space". Not for driving a Tauri app in a test (the `manual-test` skill,
  `references/tauri-app.md`). Tauri startup time on macOS is this skill's
  `references/startup-time.md`.
---

# Rust and Tauri builds that do not fill the disk

A cargo `target/` is the biggest thing a Rust or Tauri tree makes, and it grows without limit: cargo keeps every build variant of a crate, a new one for each dependency change and each package set a command builds, and deletes none.

## The cargo config

`wire.sh` links `<workspace>/.cargo/config.toml` to [assets/cargo-config.toml](assets/cargo-config.toml). Cargo reads it from every tree below the workspace root, worktrees and scratch trees included, and no repo file changes. It builds the dev profile with no debug info: with debug info on, macOS keeps every object file in `target/`, and each incremental rebuild adds a new set. A panic still prints its file and line; a backtrace names functions only.

- **Never override it** in a repo's `Cargo.toml` or with `CARGO_PROFILE_DEV_DEBUG`. When you need full debug info for a debugger session, set it for that one build and `cargo clean` afterwards.
- **A workspace with its own `.cargo/config.toml`** keeps it, because `wire.sh` does not replace a real file. Copy the profile lines into it.

## Where a build runs

- **In a git worktree under `.workspace/.wt/`**, never in a board item's folder. A scratch export that has to build takes `--target-dir` outside the board.
- **A build you install holds the default branch's newest commit.** Before you build an app you will install, merge the local default branch into the tree's branch and check that `git merge-base --is-ancestor <default branch> HEAD` passes; install only a bundle built after that check, since an older base takes back every change other sessions landed since.
- **One `target/` per tree, never a `CARGO_TARGET_DIR` shared with another checkout of the same workspace.** Cargo names a workspace member's build by its path inside the workspace, so every checkout that shares it uses one test binary and its freshness record: after a worktree builds a change, `cargo test` in the untouched checkout runs the worktree's binary as up to date, and a reviewer's mutant ran in place of the real tree's tests that way. A shared directory also blocks each build on cargo's lock. Brief a reviewer's or tester's worktree with its own `target/`, seeded as the next line says.
- **Seed a new worktree's `target/` with an APFS clone of a lean one**, right after `git worktree add` and before its first build: `cp -c -R <checkout>/target <worktree>/target`. The clone shares its blocks until cargo rewrites them, so the worktree adds only what its change rebuilds. Seed only from a `target/` built from the same `Cargo.lock`, holding little more than one build, and with no build writing to it; otherwise build from empty.
- **A tester or a freeze builds with `CARGO_INCREMENTAL=0`.** Incremental state only speeds up the next edit, and a frozen tree has none.
- **A tree moved to another folder needs `cargo clean` before its next build.** Build-script output under `target/` keeps the old absolute path, so tauri's build script fails with "failed to read plugin permissions" naming the old folder, and clippy and `cargo test` fail with it.
- **`tauri build --no-bundle`** when nothing needs the `.app` or the installer. A bundle is a full copy of the binary and its assets under `target/<profile>/bundle/`.

## What the board item keeps

Copy the binaries a run needs into the item's `bin/` with `cp -c` (an APFS clone, so every copy of one build shares its blocks), and record each one's hash. Copy a binary once per item and point the run at that copy, never one copy per run folder. Never copy a `target/` onto the board. Every binary there can be rebuilt from the item's patch.

## Cleanup

- **When an item's patch is saved**, run `cargo clean` in the tree you built it in, unless that tree is frozen for a tester.
- **When a frozen build's tester is done**, clean its tree. The binaries in the item's `bin/` stay.
- **A `target/` over 30 GB is cleaned at a session start.** `wire.sh` adds `scripts/cap-targets.sh` as a background `SessionStart` hook: it runs `cargo clean` on each `target/` under `source/` and `.workspace/.wt/` that is over the cap and that no build wrote to in the last 30 minutes, and logs each clean to `.workspace/cap-targets.log`. `sh "$HOME"/workspace/agents/skills/tauri-builds/scripts/test_cap_targets.sh` is its self-check.
- **At a park**, the handover names each tree that still holds a `target/` and why.
- **To find what is left**, run the read-only audit from the workspace root:

  ```bash
  sh "$HOME"/workspace/agents/skills/tauri-builds/scripts/stale-targets.sh
  ```

  It lists each `target/` under `source/`, `.workspace/.wt/` and `.workspace/board/artifacts/` with its size and the board item above it, with that item's status; a checkout's shows `(checkout)`. `sh "$HOME"/workspace/agents/skills/tauri-builds/scripts/test_stale_targets.sh` is its self-check. Cargo writes `CACHEDIR.TAG` into every `target/` it makes, and `.rustc_info.json` into every one it builds in; a `target/` made before cargo got there holds only the second, as the monorepo's did on 2026-11-24 at 22 GB, unseen by the cap. The audit and the cap find a `target/` by either file, and `cargo clean` refuses `--target-dir` on one with no tag, so the cap cleans a tree's own `target/` as its default. Delete only a folder that holds one of them, and only when its tree's item is saved or done. The source tree, its patches and `node_modules` stay unless the item is finished.
