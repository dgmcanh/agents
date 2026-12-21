#!/usr/bin/env python3.14
"""`cargo clean` each cargo target/ under source/ and .workspace/.wt that is over the cap and idle; the next build refills it.

usage: cap-targets.py [workspace-root, default $CLAUDE_PROJECT_DIR] [cap-GB, default 30]. One line per clean goes to <root>/.workspace/cap-targets.log.
Runs as a SessionStart hook on python3.14 directly, standard library only.
"""

import datetime
import json
import os
import pathlib
import subprocess
import sys
import time

IDLE_SECONDS = 30 * 60


def targets(root, folders):
    for top in (root / f for f in folders):
        for d, dirs, _ in os.walk(top):
            if "target" in dirs:
                yield pathlib.Path(d, "target")
            dirs[:] = [x for x in dirs if x not in ("node_modules", ".git", "target")]


def cargo_made(t):
    """Its tag, or its rustc cache where a folder made before cargo got no tag."""
    return (t / "CACHEDIR.TAG").is_file() or (t / ".rustc_info.json").is_file()


def recently_written(t, now):
    """A build in the last 30 minutes may still run what it built."""
    for d, dirs, files in os.walk(t):
        depth = len(pathlib.Path(d).relative_to(t).parts)
        if any(now - os.lstat(os.path.join(d, x)).st_mtime < IDLE_SECONDS for x in [*dirs, *files]) or (
            depth == 0 and now - os.lstat(d).st_mtime < IDLE_SECONDS
        ):
            return True
        if depth >= 2:
            dirs[:] = []
    return False


def size_kb(t):
    return int(subprocess.run(["du", "-sk", str(t)], capture_output=True, text=True).stdout.split()[0])


def clean(t):
    try:
        return clean_with_cargo(t)
    except FileNotFoundError:
        return "cargo clean failed"


def clean_with_cargo(t):
    manifest = t.parent / "Cargo.toml"
    meta = subprocess.run(
        ["cargo", "metadata", "--format-version", "1", "--no-deps", "--manifest-path", str(manifest)],
        capture_output=True,
        text=True,
    )
    own = json.loads(meta.stdout).get("target_directory") if meta.returncode == 0 else None
    # cargo refuses --target-dir on a folder with no CACHEDIR.TAG, so the tree's own target/ is cleaned as its default
    extra = [] if own == str(t.resolve()) else ["--target-dir", str(t)]
    r = subprocess.run(["cargo", "clean", "--manifest-path", str(manifest), *extra], capture_output=True)
    return "cleaned" if r.returncode == 0 else "cargo clean failed"


def main(argv):
    argv = argv or [os.environ.get("CLAUDE_PROJECT_DIR", "")]
    if not argv[0] or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    root, cap_gb = pathlib.Path(argv[0]), int(argv[1]) if len(argv) > 1 else 30
    os.chdir(root)
    folders = [f for f in ("source", ".workspace/.wt") if pathlib.Path(f).is_dir()]
    now = time.time()
    for t in targets(pathlib.Path("."), folders):
        if not cargo_made(t):
            continue
        kb = size_kb(t)
        if kb <= cap_gb * 1048576 or recently_written(t, now):
            continue
        result = clean(t)
        pathlib.Path(".workspace").mkdir(exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(".workspace/cap-targets.log", "a") as log:
            log.write(f"{stamp}\t{result}\t{kb // 1048576} GB\t{t.as_posix().removeprefix('./')}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
