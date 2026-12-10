#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""The workspace's self-review defect log: one JSON line per mistake found in code after it was written.

usage:
  defect-log.py add --class C --where W --found-by F (--pattern ID | --new) [--date D] MISTAKE
  defect-log.py tag --pattern ID N [N ...]      set the pattern of sightings N (line numbers, from `list`)
  defect-log.py list [--class C] [--unmatched]  the sightings, numbered
  defect-log.py stats [--since D]               walk yield per class and per week, and the patterns to retire

The class is a row of checklist.md; its patterns are the Id rows of the class file that row links. An add with
neither --pattern nor --new is refused and lists the class's patterns, unless the class has none yet.
"""

import argparse, collections, datetime, fcntl, json, pathlib, re, sys

FOLDER = pathlib.Path(".workspace/self-review")
LOG = FOLDER / "defect-log.jsonl"
FINDERS = ["walk", "reviewer", "tester", "manual-test", "bot", "person", "ci", "others-pr"]
OWN_LATER = set(FINDERS) - {"walk", "others-pr"}
REFRESH_AT = 30
RETIRE_DAYS = 60


def cells(line):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip()[1:-1])]


def classes(root):
    """Each checklist class with its patterns, {class: {pattern id: text}}, in checklist order."""
    out = {}
    for line in (root / FOLDER / "checklist.md").read_text().splitlines():
        if not line.startswith("| ") or line.startswith("| ---"):
            continue
        c = cells(line)
        link = re.search(r"\]\(([^)]+)\)", c[1]) if len(c) > 1 else None
        if c[0] == "Class" or not link:
            continue
        rows = [cells(l) for l in (root / FOLDER / link.group(1)).read_text().splitlines() if l.startswith("| ")]
        out[c[0]] = {r[0]: r[1] for r in rows if re.fullmatch(r"[a-z0-9-]+-\d+", r[0])}
    return out


def read(root):
    path = root / LOG
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()] if path.exists() else []


def find_root(start):
    for d in [start, *start.parents]:
        if (d / FOLDER / "checklist.md").is_file():
            return d
    sys.exit(f"no {FOLDER}/checklist.md in {start} or above it")


def yield_line(c):
    total = c["walk"] + c["later"]
    return f"{c['walk']}/{total} = {round(100 * c['walk'] / total)}%" if total else "no finds"


def add(a, root, known):
    if a.klass not in known:
        sys.exit(f"`{a.klass}` is not a class of checklist.md: use its exact name, or add the class there first")
    patterns = known[a.klass]
    if a.pattern and a.pattern not in patterns:
        sys.exit(f"`{a.pattern}` is not a pattern of {a.klass}. Nothing written. Its patterns: {', '.join(patterns)}")
    if patterns and not a.pattern and not a.new:
        counts = collections.Counter(s["pattern"] for s in read(root))
        print(
            f"Nothing written. Rerun with --pattern ID when one of the {a.klass} patterns below is this mistake, else --new."
        )
        for pid, text in patterns.items():
            print(f"  {pid} ({counts[pid]}) {text}")
        return 1
    entry = {"date": a.date.isoformat(), "found_by": a.found_by, "where": a.where, "class": a.klass}
    entry |= {"pattern": a.pattern, "mistake": a.mistake}
    with open(root / LOG, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)  # another session's add waits, so no line interleaves
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    unmatched = sum(1 for s in read(root) if unmatched_(s, known))
    print(f"added sighting {len(read(root))}" + (f" ({a.pattern})" if a.pattern else " (no pattern)"))
    if unmatched >= REFRESH_AT:
        print(f"refresh due: {unmatched} sightings carry no live pattern; the refresh in checklist.md says how")
    return 0


def tag(a, root, known):
    owner = next((k for k, p in known.items() if a.pattern in p), None)
    if not owner:
        sys.exit(f"`{a.pattern}` is in no class file. Nothing written.")
    with open(root / LOG, "r+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        rows = [json.loads(l) for l in f.read().splitlines() if l.strip()]
        for n in a.numbers:
            if not 1 <= n <= len(rows):
                sys.exit(f"sighting {n}: the log has 1 to {len(rows)}. Nothing written.")
            if rows[n - 1]["class"] != owner:
                sys.exit(f"sighting {n} is in class {rows[n - 1]['class']}, {a.pattern} in {owner}. Nothing written.")
        for n in a.numbers:
            rows[n - 1]["pattern"] = a.pattern
        f.seek(0)
        f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
        f.truncate()
    print(f"tagged {len(a.numbers)} sightings {a.pattern}")
    return 0


def unmatched_(s, known):
    """No pattern, or one a refresh merged or deleted from its class file."""
    return s["pattern"] not in known.get(s["class"], {})


def list_(a, root, known):
    for n, s in enumerate(read(root), 1):
        if (not a.klass or s["class"] == a.klass) and (not a.unmatched or unmatched_(s, known)):
            print(
                f"{n} | {s['date']} | {s['found_by']} | {s['where']} | {s['class']} | {s['pattern'] or '-'} | {s['mistake']}"
            )
    return 0


def stats(a, root, known):
    rows = [s for s in read(root) if s["date"] >= a.since]
    per_class, per_week, total = (
        collections.defaultdict(collections.Counter),
        collections.defaultdict(collections.Counter),
        collections.Counter(),
    )
    for s in rows:
        side = "walk" if s["found_by"] == "walk" else "later" if s["found_by"] in OWN_LATER else None
        if side:
            week = datetime.date.fromisoformat(s["date"]).strftime("%G-W%V")
            for c in (per_class[s["class"]], per_week[week], total):
                c[side] += 1
    print(f"sightings since {a.since}: {len(rows)}; walk yield {yield_line(total)} (own code; others' PRs left out)")
    finders = collections.Counter(s["found_by"] for s in rows)
    print("by finder: " + ", ".join(f"{f} {finders[f]}" for f in FINDERS))
    print("\nclass | walk | later | yield | no live pattern")
    for k in known:
        c = per_class[k]
        open_ = sum(1 for s in rows if s["class"] == k and unmatched_(s, known))
        print(f"{k} | {c['walk']} | {c['later']} | {yield_line(c)} | {open_}")
    print("\nweek | walk | later | yield")
    for w in sorted(per_week):
        print(f"{w} | {per_week[w]['walk']} | {per_week[w]['later']} | {yield_line(per_week[w])}")
    cutoff = (datetime.date.today() - datetime.timedelta(days=RETIRE_DAYS)).isoformat()
    last = {}
    for s in read(root):
        if s["pattern"]:
            last[s["pattern"]] = max(last.get(s["pattern"], ""), s["date"])
    stale = [p for ps in known.values() for p in ps if p in last and last[p] < cutoff]
    print(f"\npatterns with no sighting since {cutoff}: {', '.join(stale) or 'none'}")
    return 0


def main(argv):
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="command", required=True)
    pa = sub.add_parser("add")
    pa.add_argument("mistake")
    pa.add_argument("--class", dest="klass", required=True)
    pa.add_argument("--where", required=True)
    pa.add_argument("--found-by", required=True, choices=FINDERS)
    pa.add_argument("--date", type=datetime.date.fromisoformat, default=datetime.date.today())
    pick = pa.add_mutually_exclusive_group()
    pick.add_argument("--pattern")
    pick.add_argument("--new", action="store_true")
    pt = sub.add_parser("tag")
    pt.add_argument("--pattern", required=True)
    pt.add_argument("numbers", type=int, nargs="+")
    pl = sub.add_parser("list")
    pl.add_argument("--class", dest="klass")
    pl.add_argument("--unmatched", action="store_true")
    ps = sub.add_parser("stats")
    ps.add_argument("--since", default="0000-00-00")
    for s in (pa, pt, pl, ps):
        s.add_argument("--root", type=pathlib.Path)
    a = p.parse_args(argv)
    root = a.root or find_root(pathlib.Path.cwd())
    return {"add": add, "tag": tag, "list": list_, "stats": stats}[a.command](a, root, classes(root))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
