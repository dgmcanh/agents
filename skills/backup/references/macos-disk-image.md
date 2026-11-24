# macOS encrypted disk images, run by an agent

This page is the measured behaviour of the macOS disk image commands when an agent runs them with no terminal, and what `scripts/backup.py` does because of it. Measured on macOS 27.2 with an exFAT drive on USB.

## What each command does

The table shows each command as an agent's Bash call runs it, with no terminal attached.

| Command | With no terminal |
| --- | --- |
| `hdiutil create -encryption` | Fails with `Inappropriate ioctl for device`. macOS marks `hdiutil create`, `attach` and `detach` as deprecated |
| `diskutil image create blank --encrypt` | Needs a terminal: it asks `Enter a new password` and `Re-enter new password` there. With `--stdinpassphrase` it reads the passphrase from stdin |
| `diskutil image attach` on an encrypted image | Hangs and shows no window. With `--stdinpassphrase` it mounts the image |
| `diskutil image info` on an encrypted image | Hangs and shows no window |
| `hdiutil attach` on an encrypted image | Opens a password window on the user's screen. On an ASIF image it then fails with `this image format is not supported by hdiutil` |
| `open <image>` | Starts `DiskImageMounter`, which shows the password window and mounts the image once the user answers |
| `diskutil eject <mount point>` | Unmounts the image volume |

## What follows for an agent

- **Never run `hdiutil attach` or `open` on an encrypted image as a probe.** Each one puts a password window on the user's screen. Stopping `hdiutil` does not close its window: the `diskimages-helper` process it started holds the window until that process is killed.
- **A test image takes a throwaway passphrase on stdin**, for the create and for the attach: `printf '<throwaway>' | diskutil image create blank --encrypt --stdinpassphrase …`. The user's own passphrase never goes on stdin, since the agent would then hold it.
- **The user's image is created by the user in a terminal** and mounted through `open`, so macOS alone holds the passphrase.

## Other facts the script relies on

- An ASIF image is sparse. `--size` is the ceiling it can grow to, and the file on the drive is as large as what it holds: an image holding a 9.66 GB archive was a 9.69 GB file.
- The image mounts as APFS on an exFAT drive, so the archive can exceed 4 GB and keeps a normal file name.
- exFAT cannot hold extended attributes, so macOS writes a `._claude-backup.asif` file beside the image.
- `zstd -o <file>` creates the output file only once it has data to write. With a small input the file appears when `tar` ends.
- `bsdtar` writes an AppleDouble member, `._<name>`, for a file with extended attributes unless it gets `--no-mac-metadata`.
- Python's default `SIGTERM` action skips `finally` blocks, so the script installs a handler that exits through them.

## Validity check

Run on a throwaway image in a temp folder; the first command hangs while the behaviour holds, so stop it after a few seconds.

```sh
printf 'throwaway' | diskutil image create blank --encrypt --stdinpassphrase --format ASIF --size 100m --volumeName probe /tmp/probe.asif
diskutil image attach /tmp/probe.asif </dev/null          # hangs, no window: still true
printf 'throwaway' | diskutil image attach --stdinpassphrase /tmp/probe.asif   # prints /Volumes/probe
diskutil eject /Volumes/probe && rm /tmp/probe.asif
```
