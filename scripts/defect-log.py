#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Add a mistake to the workspace's self-review defect log, one row per kind of mistake.

usage: defect-log.py add --class C --where W --found-by F --step S [--same N [--reword] | --new] [--date D] [--root R] MISTAKE

An add with neither --same nor --new is refused, listing the rows of its class and the rows whose words overlap it;
rerun with --same N to add this sighting to row N, a row of the same class, or --new when no row is the same mistake.
A class with no rows and no overlap is added at once. The class must be a row of checklist.md beside the log. Row numbers never change.
"""

import argparse, datetime, fcntl, pathlib, re, sys

LOG = pathlib.Path(".workspace/self-review/defect-log.md")
SEP = "| --- | --- | --- | --- | --- | --- |"
OVERLAP = 0.5
STOP = set(
    "a an the of to in on is it its and or not no by for from with as at that this be are was does do what which new still".split()
)


def words(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP}


def overlap(a, b):
    wa, wb = words(a), words(b)
    return len(wa & wb) / min(len(wa), len(wb)) if wa and wb else 0.0


def cells(line):
    """The cells of a table row, kept in their escaped form; a `\\|` inside a cell is not a border."""
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip()[1:-1])]


def esc(value):
    return value.replace("|", "\\|")


def joined(old, new):
    items = [x.strip() for x in old.split(",") if x.strip()]
    return ", ".join(items + [new] if new not in items else items)


def find_root(start):
    for d in [start, *start.parents]:
        if (d / LOG).is_file():
            return d
    sys.exit(f"no {LOG} in {start} or above it")


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["add"])
    p.add_argument("mistake")
    p.add_argument("--class", dest="klass", required=True)
    p.add_argument("--where", required=True)
    p.add_argument("--found-by", required=True)
    p.add_argument("--step", required=True)
    p.add_argument("--date", default=datetime.date.today().isoformat())
    p.add_argument("--root", type=pathlib.Path)
    p.add_argument("--same", type=int)
    p.add_argument("--reword", action="store_true")
    p.add_argument("--new", action="store_true")
    a = p.parse_args(argv)

    root = a.root or find_root(pathlib.Path.cwd())
    log = root / LOG
    checklist = log.with_name("checklist.md").read_text()
    classes = {cells(l)[0] for l in checklist.splitlines() if l.startswith("| ") and not l.startswith("| ---")}
    if a.klass not in classes - {"Class"}:
        sys.exit(f"`{a.klass}` is not a row of checklist.md: add the row there first, or use its exact name")

    with open(log, "r+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)  # another session's write waits, so neither loses a row
        head, sep, body = f.read().partition(SEP + "\n")
        if not sep:
            sys.exit(f"no table header in {log}")
        lines = body.splitlines()
        rows = [cells(l) for l in lines if l.startswith("| ")]
        tail = [l for l in lines if not l.startswith("| ")]

        if a.same:
            if not 1 <= a.same <= len(rows):
                sys.exit(f"--same {a.same}: the log has rows 1 to {len(rows)}")
            r = rows[a.same - 1]
            if r[4] != a.klass:  # a row number nothing in the file shows is easy to get wrong: a grep line number
                sys.exit(
                    f"--same {a.same} is a {r[4]} row: {r[3]}\nNothing written. Rerun without --same to list the rows to pick from."
                )
            r[0], r[1], r[2] = max(r[0], a.date), joined(r[1], esc(a.found_by)), joined(r[2], esc(a.where))
            if a.reword:
                r[3] = esc(a.mistake)
            done = f"updated row {a.same}: {r[3]}"
        else:
            scored = [(overlap(a.mistake, r[3]), i, r) for i, r in enumerate(rows, 1)]
            near = [(sc, i, r) for sc, i, r in scored if sc >= OVERLAP or r[4] == a.klass]
            if near and not a.new:
                print("Nothing written. Each row below is in the same class or shares words with this mistake. Rerun")
                print("with --same N when one is the same mistake (--reword to make its text general), else --new.")
                for sc, i, r in sorted(near, key=lambda h: (-h[0], h[1])):
                    print(f"  {i} | {r[4]} | {r[3]} | {r[2][:60]}  ({sc:.2f})")
                return 1
            rows.append([a.date, esc(a.found_by), esc(a.where), esc(a.mistake), a.klass, esc(a.step)])
            done = f"added row {len(rows)}"

        f.seek(0)
        f.write(head + sep + "".join("| " + " | ".join(r) + " |\n" for r in rows) + "".join(t + "\n" for t in tail))
        f.truncate()
    print(done)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
