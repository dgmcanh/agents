---
name: backup
description: "Back up `~/workspace` and the user-level Claude Code config, every `~/.claude*` entry, to an external drive: one verified `tar.zst` archive inside an encrypted disk image on the drive, each run replacing the backup before it, with build and dependency folders left out. Runs only as `/backup`, with the volume name as its one argument. Not for freeing disk (`workspace-cleanup`) and not for removing a project (`remove-project`)."
argument-hint: "[volume]"
disable-model-invocation: true
---

# Backup

One run writes one archive, `backup-<date>-<time>.tar.zst`, into the encrypted image `claude-backup.asif` on the external drive. `scripts/backup.py` owns the whole run: the listing, the archive, the read-back and the eject of the image. The image holds one backup: a run that verifies removes the backup of the run before it. A backup changes nothing in a workspace, so it takes no board item.

## Run it

1. Start the script in the background, since a full run outlasts the foreground limit of a Bash call. The volume defaults to `External`.

   ```sh
   uv run ~/.handbook/parts/housekeeping/skills/backup/scripts/backup.py [volume]
   ```

2. Exit code `3` means the drive holds no image yet. The script prints a `diskutil image create blank --encrypt` command: give it to the user to run in their own terminal, where macOS asks for the passphrase. Never run it yourself and never add `--stdinpassphrase`, since the passphrase would then pass through the session.
3. With an image in place, the script opens it and macOS shows its own password window. Tell the user the window is theirs to answer. The script waits 300 seconds for the volume to mount.
4. When it ends, relay its report: the archive name, its size, the entry count, the earlier backup under `replaced`, each path under `vanished during the run` and the `tar warnings`. A vanished path is a file deleted while the run read the tree, such as a temp file of a live session.

The script keeps an archive only when a second reader finds every listed entry in it and a sample of files matches the disk byte for byte. A run that fails leaves no new archive and leaves the earlier backup in place.

## What goes in

The sources are `~/workspace` and every `~/.claude*` entry. `SKIP_ANYWHERE` and `SKIP_IN_CLAUDE_DIR` in the script are the names left out, and a build output folder is left out only beside the manifest a part's `build.toml` in the parts store declares. `build`, `out`, `dist` and `coverage` stay in, since real source folders carry those names too. To leave out another name, add it to the script's list and a case to `scripts/test_backup.py`.

## When a run fails

The table shows each message the script ends on and the step that follows.

| Message | Cause | Do |
| --- | --- | --- |
| `is not a mounted volume` | The drive is not connected, or it has another name | Run `ls /Volumes` and ask the user which volume to use |
| `did not mount within 300 seconds` | The password window was closed or left open | Ask the user to close the window, then run the script again |
| `warning: … is still mounted and unlocked` | macOS refused the eject, so the image stays readable | Ask the user to eject `claude-backup` in Finder |
| `still on disk but not in the archive` | A file the user cannot read | Name the paths to the user; they fix the permission or ask for the name to be left out |
| `has … free, the sources hold …` | The image lacks room for the new archive beside the earlier backup, or the drive is full | Tell the user the sizes; removing the earlier backup first is theirs to decide |
| `another backup run is writing to` | A run on the same image is still going | Wait for that run; never start a second one |
| `a link at the top level` | `~/workspace` or a `~/.claude*` entry is a symlink | Tell the user its target stays outside the backup |

## Never

- **Never delete, move or overwrite an archive or the image by hand** — the archive can be the last copy of a file. The script removes the earlier backup itself, and only after the new one verified.
- **Never eject the drive.** The script ejects the image only; the drive is the user's to eject.
- **Never write an archive outside the image** with `--dest` on a real home folder, since it holds sign-in files and `.env` files in the clear. `--dest` and `--home` exist for the test.

## Restore

The user opens `claude-backup.asif` in Finder and answers the password window; the archives are then under `/Volumes/claude-backup`. Member paths are relative to the home folder.

| Job | Command |
| --- | --- |
| Find a path | `zstd -dc <archive> \| tar -tf - \| grep <name>` |
| Restore one file or folder | `zstd -dc <archive> \| tar -xf - -C <empty folder> <member path>` |
| Restore everything | `zstd -dc <archive> \| tar -xf - -C "$HOME"` |

Restore one file into an empty folder first and copy it into place from there. A restore of everything overwrites the files in the home folder, so ask before it. Restore to the same home path: a `git worktree` and the links of a second Claude account hold absolute paths.

## Testing a change to the script

[references/macos-disk-image.md](references/macos-disk-image.md) holds how each disk image command behaves with no terminal. Read it before any run that touches an image: a probe with the wrong command puts a password window on the user's screen.


`uv run ~/.handbook/parts/housekeeping/skills/backup/scripts/test_backup.py` drives the script on a fixture home in a temp folder and prints `ok` or `FAIL` per case.
