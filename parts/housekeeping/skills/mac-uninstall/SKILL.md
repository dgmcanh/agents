---
name: mac-uninstall
description: >-
  Remove a Mac app, CLI or installer-script install together with everything it left — app
  bundle, caches, settings, containers, launch jobs, command links, shell lines — and prove
  nothing is left. Load it when the user says "uninstall it", "I've installed X with curl …,
  now you uninstall it", "find X left-overs on this mac, clean them up", "remove X and its
  leftovers" or "clean up the browser leftovers". Not for a project under a workspace (the
  `remove-project` skill) and not for a branch or worktree.
---

# Mac uninstall

A one-off uninstall is still work the board rule in `.claude/parts/board/rules/board.md` covers.

## Find what it installed

- **Read the installer, never run it.** For a `curl … | sh` install, download the script and every script it fetches into the scratchpad and read where they write: binaries, `~/.local/bin` links, data and state folders, launch jobs, shell rc lines.
- **Search by the bundle id, not only the name.** Read `CFBundleIdentifier` from the app's `Contents/Info.plist`, or from a leftover plist name when the app is gone. A short name matches unrelated files (`dia` hits `media`, `dialog`, a `transformers/models/dia` folder), so judge each hit.
- **A vendor's other app shares its prefix**: every `company.thebrowser.*` file belonged to Arc, still installed, not Dia. Keep the files of an app that is still installed.
- **Where to look**, by name and bundle id:
  - `/Applications`, `~/Applications`
  - `~/Library/` `Application Support`, `Caches`, `Preferences`, `Containers`, `Group Containers`, `Saved Application State`, `HTTPStorages`, `WebKit`, `Logs`, `LaunchAgents`
  - `/Library/LaunchAgents`, `/Library/LaunchDaemons`, `/Library/PrivilegedHelperTools`
  - `~/.local/bin`, `~/.local/share`, `~/.local/state`, `~/.config`, and the shell rc files
  - `/private/var/folders/*/*/C` and `…/T`, which hold per-app caches and temp folders
  - `pkgutil --pkgs`, `brew list`, `launchctl list`, and the login items
  - the Dock: `defaults export com.apple.dock - | grep -i <bundle id>`, since a tile outlives its app as a "?" icon
  - `find ~/Library -maxdepth 5 -iname '*<bundle id>*'`: a system or SDK folder holds one folder per app (`Caches/com.apple.nsurlsessiond/Downloads/<bundle id>`, `Application Support/io.branch/<bundle id>`)

## Remove it

1. Stop it the way it offers: its own stop command (`hc server stop`), then `launchctl bootout` for a launch job, then `kill` by PID. Never `pkill -f`.
2. Uninstall through what installed it: the app's own uninstaller, `brew uninstall --zap <cask>`, or `pkgutil --files <id>` for the list and then `pkgutil --forget <id>`.
3. Move what is left to the Trash with `trash <path>`, never `rm -rf`, since a name match can be wrong; then `defaults delete <bundle id>`. A folder that holds the user's own data, such as a browser profile under `Application Support`, is named in the reply before it moves.
4. Remove its Dock tile: `defaults export com.apple.dock <file>`, load it with `plistlib` under `uv run python` and drop every `persistent-apps` and `recent-apps` entry whose `tile-data.bundle-identifier` is the app's, `defaults import com.apple.dock <file>`, then `killall Dock`.
5. Search again by name and bundle id, and run `command -v` for each command it put on the `PATH`. The reply lists what was removed, what was kept and why, and what is left.

## What only the user can remove

- **`~/Library/Containers/<bundle id>` refuses `rm` with "Operation not permitted"**: macOS lets only the owning app delete it, unless the terminal has Full Disk Access. The VS Code terminal has none, so a `!` command from the prompt fails too. Ask the user to open the folder in Finder (⌘⇧G, `~/Library/Containers/`) and drag it to the Trash.
- **A `com.apple.WebKit.*+<bundle id>` folder under `/private/var/folders/…/T` carries the System Integrity Protection lock** (the `com.apple.rootless` attribute): no user, root included, can delete it. When it is empty, leave it and say so.
