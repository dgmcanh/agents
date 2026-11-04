#!/usr/bin/env -S uv run --script
"""Diffs the old script's json of a markdown board, mapped to the new statuses and ids, against the new script's json after migrate.
Usage: migrate_check.py <old.json> <new.json> [<board root>]; prints each difference and exits 1 on any.
The root resolves an absolute evidence: path into the board, so a rename under it is followed."""

import json
import posixpath
import re
import sys

MAP = {
    "backlog": ("todo", ""),
    "specified": ("todo", "specified"),
    "building": ("in progress", ""),
    "built": ("in review", ""),
    "testing": ("in review", "testing"),
    "blocked": ("on hold", "blocked"),
    "done": ("done", ""),
    "dropped": ("done", None),
}
LINE = re.compile(r"^(\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?) (\S+?):?( \([^)]*\))?(: ?(.*))?$")


def ruling(note):
    n = note.lower()
    for reason, words in (
        ("wont do", ("wontfix", "wont do", "won't do")),
        ("duplicate", ("duplicate",)),
        ("spec", ("spec",)),
        ("known", ("known",)),
    ):
        if any(re.search(r"\b" + re.escape(w) + r"\b", n) for w in words):
            return reason
    return "wont do"


def map_line(line):
    m = LINE.match(line)
    if not m or m.group(2) not in MAP:
        return line
    at, word, owner, _, note = m.groups()
    status, reason = MAP[word]
    if reason is None:
        reason = ruling(note or "")
    s = status + (f"/{reason}" if reason else "")
    return f"{at} {s}{owner or ''}" + (f": {note}" if note else "")


def renames(items):
    counts = {}
    for i in items:
        counts[i["id"]] = counts.get(i["id"], 0) + 1
    first = {(i["topic"], i["block"], i["id"]): f"{i['topic']}.{i['id']}" for i in items if counts[i["id"]] > 1}
    again = {}
    for v in first.values():
        again[v] = again.get(v, 0) + 1
    return {k: (f"{k[0]}.{k[1]}.{k[2]}" if again[v] > 1 else v) for k, v in first.items()}


def moved_evidence(ev, old_dir, new_dir, moves):
    rel, _, anchor = ev.partition("#")
    if not rel:
        return ev
    if posixpath.isabs(rel):
        if not ROOT or not rel.startswith(ROOT + "/"):
            return ev
        target = ROOT + "/" + moved_evidence(posixpath.relpath(rel, ROOT), "", "", moves)
        return target + ("#" + anchor if anchor else "")
    target = posixpath.normpath(posixpath.join(old_dir, rel))
    for a, b in moves.items():
        if target == a or target.startswith(a + "/"):
            target = b + target[len(a) :]
    out = posixpath.relpath(target, new_dir)
    return ev if out == posixpath.normpath(rel) else out + ("#" + anchor if anchor else "")


def mapped_old(items):
    ren = renames(items)
    paths = {(i["topic"], i["block"], i["id"]): i["path"].removesuffix("/item.md") for i in items}
    moves = {paths[k]: posixpath.join(posixpath.dirname(paths[k]), v) for k, v in ren.items()}
    out = {}
    for i in items:
        status, reason = MAP[i["status"]]
        lines = [map_line(x) for x in i["log"]]
        if reason is None:
            last = next((x for x in reversed(i["log"]) if LINE.match(x) and LINE.match(x).group(2) == "dropped"), "")
            reason = ruling((LINE.match(last).group(5) or "") if last else "")
        key = (i["topic"], i["block"], i["id"])
        new_id = ren.get(key, i["id"])
        fixes = ren.get(next((k for k in ren if k[0] == i["topic"] and k[2] == i["fixes"]), None), i["fixes"])
        out[new_id] = {
            **{
                k: i[k]
                for k in (
                    "topic",
                    "kind",
                    "title",
                    "owner",
                    "since",
                    "size",
                    "rows",
                    "landed",
                    "jira",
                    "pr",
                )
            },
            "id": new_id,
            "status": status,
            "reason": reason,
            "fixes": fixes,
            "path": posixpath.join(posixpath.dirname(paths[key]), new_id),
            "evidence": moved_evidence(
                i["evidence"], paths[key], posixpath.join(posixpath.dirname(paths[key]), new_id), moves
            ),
            "log": lines,
        }
    return out


ROOT = ""


def main():
    global ROOT
    ROOT = sys.argv[3].rstrip("/") if len(sys.argv) > 3 else ""
    old = mapped_old(json.load(open(sys.argv[1])))
    new = {i["id"]: i for i in json.load(open(sys.argv[2]))}
    bad = 0
    for iid in sorted(set(old) | set(new)):
        if iid not in new:
            print(f"{iid}: in the old board only")
            bad += 1
            continue
        if iid not in old:
            print(f"{iid}: in the new board only")
            bad += 1
            continue
        for k, v in old[iid].items():
            if new[iid].get(k) != v:
                print(f"{iid}.{k}: old {v!r} new {new[iid].get(k)!r}")
                bad += 1
    print(f"{len(old)} old items, {len(new)} new items, {bad} differences")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
