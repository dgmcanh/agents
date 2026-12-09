"""The detail lists of the board page: per item its evidence, its other artifacts and its docs, as paths the page shows
straight from the workspace, so a board write generates nothing but board.html."""

import collections
import os
import re

FILE_CAP = 100  # files listed per item
SKIP_DIRS = {".terraform", "Code Cache", "Cache_Data", "GPUCache", "node_modules", ".git"}


def skipped(n):
    """A dot file, a cache folder, or a draft path, which agents never open."""
    return n.startswith(".") or n in SKIP_DIRS or os.path.splitext(n)[0] == "draft" or n.startswith("draft-")


def files(top):
    """Every regular file at or under top, sorted, each folder's files before its subfolders; a socket, a FIFO or a
    dangling link is no file. Read from the directory entries, so only a symlink costs a stat."""
    if not os.path.isdir(top):
        return [top] if not skipped(os.path.basename(top)) and os.path.isfile(top) else []
    try:
        with os.scandir(top) as it:
            es = sorted((e for e in it if not skipped(e.name)), key=lambda e: e.name)
    except OSError:  # a folder gone mid-walk
        return []
    out = [e.path for e in es if e.is_file()]
    for e in es:
        if e.is_dir(follow_symlinks=False):
            out += files(e.path)
    return out


def grouped(found, base):
    """The files as {folder: [[name, size], ...]}, each folder relative to base and '' for base itself."""
    out = collections.defaultdict(list)
    for p in found:
        try:
            size = os.stat(p).st_size
        except OSError:  # a file gone mid-walk
            continue
        rel = os.path.relpath(p, base)
        out[os.path.dirname(rel)].append([os.path.basename(rel), size])
    return out


def doc_src(ws, ref):
    """What a docs reference opens: the file, a folder's README.md or index.md, else the folder; None when missing."""
    path = ref.partition("#")[0].rstrip("/")
    full = os.path.normpath(os.path.join(ws, path))
    if os.path.isdir(full):
        names = (n for n in ("README.md", "index.md") if os.path.isfile(os.path.join(full, n)))
        return os.path.join(path, next(names, ""))
    return path if os.path.isfile(full) else None


def build(root, conn, items, folder):
    """Puts the detail on each item: its folder, its evidence and other artifacts as file lists, the count each list
    leaves out, and its docs.
    Returns the lists of the evidence paths outside an item folder, {path: [files, unlisted count]}, each kept once."""
    ws = os.path.dirname(os.path.dirname(root))
    docs_of = {(None, r["id"]): r["docs"] for r in conn.execute("select id, docs from topic")}
    docs_of |= {(r["topic"], r["id"]): r["docs"] for r in conn.execute("select topic, id, docs from block")}
    srcs, shared = {}, {}
    for it in items:
        d = folder(root, it)
        linked = it["evidence"].partition("#")[0]  # resolved as has_evidence in board.py resolves it
        ev = os.path.normpath(os.path.join(d, linked)) if linked else None
        if ev and (linked.endswith(".prompt.md") or (d + os.sep).startswith(ev + os.sep)):
            ev = None
        found = files(d) if os.path.isdir(d) else []
        outside = os.path.relpath(ev, ws) if ev and not ev.startswith(d + os.sep) else ""
        if outside and outside not in shared:
            far = files(ev)
            shared[outside] = [grouped(far[:FILE_CAP], ws), max(len(far) - FILE_CAP, 0)]
        prefixes = (os.path.join(d, "evidence") + os.sep,) + ((ev + os.sep,) if ev else ())
        is_ev = lambda p: p.startswith(prefixes) or p == ev
        listed = sorted(found, key=lambda f: not is_ev(f))[:FILE_CAP]
        proofs, shown = (sum(1 for f in fs if is_ev(f)) for fs in (found, listed))
        unlisted = [proofs - shown, len(found) - proofs - (len(listed) - shown)]
        det = dict(
            folder=os.path.relpath(d, ws),
            evidence=grouped([f for f in listed if is_ev(f)], d),
            artifacts=grouped([f for f in listed if not is_ev(f)], d),
            linked=outside,
            more=unlisted if any(unlisted) else None,
            docs=[],
        )
        refs = [
            ("Plan row", it["rows"]),
            ("Block doc", docs_of.get((it["topic"], it["block"]), "")),
            ("Topic doc", docs_of.get((None, it["topic"]), "")),
        ]
        for label, ref in refs:
            if ref and not re.match(r"\w+://", ref) and ref not in (x["ref"] for x in det["docs"]):
                if ref not in srcs:
                    srcs[ref] = doc_src(ws, ref)
                det["docs"].append(dict(label=label, ref=ref, src=srcs[ref]))
        it["detail"] = {k: v for k, v in det.items() if v}
    return {k: v for k, v in shared.items() if v[0]}
