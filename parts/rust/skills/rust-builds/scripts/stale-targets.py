#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""List each cargo target/ under source/, .workspace/.wt and .workspace/board: size, path, and the board item above it.

Read-only: it never deletes. usage: stale-targets.py [workspace-root] [--statuses FILE]
FILE, or - for stdin, is the board's item list as JSON ({"items": [{"id": …, "status": …}]}); without it a target
in the board shows no status.
"""

import json
import os
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
cap = __import__("cap-targets")


def root_of(argv):
    if argv:
        return pathlib.Path(argv[0])
    if os.environ.get("CLAUDE_PROJECT_DIR"):
        return pathlib.Path(os.environ["CLAUDE_PROJECT_DIR"])
    here = pathlib.Path.cwd()
    return next((p for p in (here, *here.parents) if (p / ".workspace").is_dir()), here)


def human(kb):
    for unit, size in (("T", 1 << 30), ("G", 1 << 20), ("M", 1 << 10)):
        if kb >= size:
            return f"{kb / size:.1f}{unit}"
    return f"{kb}K"


def statuses(src):
    if src is None:
        return None
    text = sys.stdin.read() if src == "-" else pathlib.Path(src).read_text()
    return {i["id"]: i["status"] for i in json.loads(text)["items"]}


def owner(t, status):
    parts = t.parts
    if parts[0] == "source":
        return "(checkout)"
    if parts[:3] != pathlib.Path(".workspace/board/artifacts").parts:
        return "-"
    if status is None:
        return "(status not given)"
    # an item folder is artifacts/<topic>/<block>/<id>, or artifacts/<topic>/<id> for a ticket
    for n in (6, 5):
        if len(parts) >= n and parts[n - 1] in status:
            return f"{'/'.join(parts[:n])} ({status[parts[n - 1]]})"
    return "(no item)"


def main(argv):
    if argv[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    src = None
    if "--statuses" in argv:
        i = argv.index("--statuses")
        if i + 1 == len(argv):
            print("--statuses needs a file, or - for stdin", file=sys.stderr)
            return 2
        src, argv = argv[i + 1], argv[:i] + argv[i + 2 :]
    status = statuses(src)
    os.chdir(root_of(argv))
    folders = [f for f in ("source", ".workspace/.wt", ".workspace/board") if pathlib.Path(f).is_dir()]
    if not folders:
        print(f"no source, .workspace/.wt or .workspace/board under {pathlib.Path.cwd()}", file=sys.stderr)
        return 0
    found = [t for t in cap.targets(pathlib.Path(), folders) if cap.cargo_made(t)]
    rows = sorted((cap.size_kb(t), t) for t in found)
    for kb, t in rows:
        print(f"{human(kb)}\t{t.as_posix()}\t{owner(t, status)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
