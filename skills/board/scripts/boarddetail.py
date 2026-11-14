"""The detail files of the board page: per item its evidence and other artifacts, per doc its text, each a small script
the page loads when a person opens the item, so board.html stays small and file:// needs no server."""

import contextlib
import hashlib
import json
import os
import re
import stat
import time

TEXT_CAP = 200_000  # bytes of one file shown
ITEM_CAP = 3_000_000  # bytes of text shown per item
FILE_CAP = 400  # files listed per item
MEDIA = {
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".gif": "image",
    ".webp": "image",
    ".svg": "image",
    ".pdf": "frame",
    ".html": "frame",
    ".htm": "frame",
    ".webm": "video",
    ".mp4": "video",
    ".mov": "video",
}
SKIP_DIRS = {".terraform", "Code Cache", "Cache_Data", "GPUCache", "node_modules", ".git"}
VERSION = "1"


def name(key):
    return hashlib.sha1(key.encode()).hexdigest()[:16] + ".js"


def skipped(n):
    """A dot file, a cache folder, or a draft path, which agents never open."""
    return n.startswith(".") or n in SKIP_DIRS or os.path.splitext(n)[0] == "draft" or n.startswith("draft-")


def files(top):
    """Every regular file at or under top, sorted, as (path, stat); a socket, a FIFO or a dangling link is no file."""
    out = []
    walk = os.walk(top) if os.path.isdir(top) else [(os.path.dirname(top), [], [os.path.basename(top)])]
    for p, ds, fs in walk:
        ds[:] = sorted(d for d in ds if not skipped(d))
        for f in sorted(fs):
            path = os.path.join(p, f)
            try:
                st = os.stat(path)
            except OSError:  # a dangling link, or a file gone mid-walk
                continue
            if not skipped(f) and stat.S_ISREG(st.st_mode):
                out.append((path, st))
    return out


def text(path, size, tail=False):
    """The file's text, its last TEXT_CAP bytes for a log, or None for a binary."""
    with open(path, "rb") as f:
        if tail and size > TEXT_CAP:
            f.seek(size - TEXT_CAP)
        raw = f.read(TEXT_CAP)
    return None if b"\0" in raw[:8192] else raw.decode("utf-8", "replace")


def entry(ws, path, st, budget):
    ext = os.path.splitext(path)[1].lower()
    e = dict(src=os.path.relpath(path, ws), size=st.st_size, kind=MEDIA.get(ext, "text"))
    if ext == ".zst":
        e["kind"] = "zst"
    elif e["kind"] == "text":
        if budget[0] <= 0:
            e["kind"] = "over"
            return e
        try:
            t = text(path, st.st_size, tail=ext == ".log")
        except OSError:  # unreadable, or gone since the walk
            e["kind"] = "unreadable"
            return e
        if t is None:
            e["kind"] = "binary"
        else:
            e["text"], e["cut"] = t, st.st_size > TEXT_CAP
            budget[0] -= len(t)
    return e


def section(body, anchor):
    """The heading the GitHub anchor names, down to the next heading of its level or higher; the whole body for none."""
    if not anchor:
        return body
    lines, fence, start, level = body.split("\n"), False, None, 0
    for i, ln in enumerate(lines):
        if ln.startswith("```"):
            fence = not fence
        m = not fence and re.match(r"(#{1,6})\s+(.*)", ln)
        if not m:
            continue
        if start is not None and len(m[1]) <= level:
            return "\n".join(lines[start:i])
        if start is None and re.sub(r"[^\w\- ]", "", m[2].strip().lower()).replace(" ", "-") == anchor:
            start, level = i, len(m[1])
    return "\n".join(lines[start:]) if start is not None else body


def doc(ws, ref):
    """A docs reference (a file, a file#anchor or a folder) as {ref, src, text} or {ref, missing}."""
    path, _, anchor = ref.partition("#")
    full = os.path.normpath(os.path.join(ws, path))
    if os.path.isdir(full):
        readme = next(
            (os.path.join(full, n) for n in ("README.md", "index.md") if os.path.isfile(os.path.join(full, n))), None
        )
        if not readme:
            names = sorted(os.path.relpath(p, full) for p, _ in files(full) if p.endswith(".md"))
            return dict(ref=ref, src=path, text="\n".join(f"- {n}" for n in names[:FILE_CAP]) or "(an empty folder)")
        full, path = readme, os.path.relpath(readme, ws)
    try:
        size = os.path.getsize(full)
        t = text(full, size) or "" if os.path.isfile(full) else None
    except OSError:
        t = None
    if t is None:
        return dict(ref=ref, missing=True)
    return dict(ref=ref, src=path, text=section(t, anchor), cut=size > TEXT_CAP)


def write(out, file, payload):
    tmp = os.path.join(out, f"{file}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        body = json.dumps(payload).replace("</", "<\\/")
        f.write(f"boardDetail({json.dumps(file)}, {body});\n")
    os.replace(tmp, os.path.join(out, file))


def build(root, conn, items, folder):
    """Writes <root>/../board-detail/<hash>.js for each item and doc whose files changed, deletes the rest, and puts the
    detail fields on each item: its file, its evidence and artifact counts, and its doc files."""
    ws, out = os.path.dirname(os.path.dirname(root)), os.path.join(os.path.dirname(root), "board-detail")
    os.makedirs(out, exist_ok=True)
    start = time.time()
    try:
        index = json.load(open(os.path.join(out, "index.json"), encoding="utf-8"))
    except OSError, ValueError:
        index = {}
    docs_of = {(None, r["id"]): r["docs"] for r in conn.execute("select id, docs from topic")}
    docs_of |= {(r["topic"], r["id"]): r["docs"] for r in conn.execute("select topic, id, docs from block")}
    keep = {"index.json"}

    def emit(key, parts, make):
        file = name(key)
        sig = hashlib.sha1(json.dumps([VERSION, parts]).encode()).hexdigest()
        if index.get(file) != sig or not os.path.exists(os.path.join(out, file)):
            write(out, file, make())
            index[file] = sig
        keep.add(file)
        return file

    done_docs = {}

    def doc_file(ref):
        if ref not in done_docs:
            full = os.path.join(ws, ref.partition("#")[0])
            stamp = [(p, s.st_mtime_ns) for p, s in files(full)] if os.path.exists(full) else None
            done_docs[ref] = emit("doc:" + ref, [ref, stamp], lambda: doc(ws, ref))
        return done_docs[ref]

    for it in items:
        d = folder(root, it)
        linked = it["evidence"].partition("#")[0]  # resolved as has_evidence in board.py resolves it
        ev = os.path.normpath(os.path.join(d, linked)) if linked else None
        if ev and (linked.endswith(".prompt.md") or (d + os.sep).startswith(ev + os.sep)):
            ev = None
        found = files(d) if os.path.isdir(d) else []
        if ev and not ev.startswith(d + os.sep):
            found += files(ev)
        is_ev = lambda p: (
            p.startswith(os.path.join(d, "evidence") + os.sep) or (ev and (p == ev or p.startswith(ev + os.sep)))
        )
        found = sorted(found, key=lambda f: not is_ev(f[0]))[:FILE_CAP]
        parts = [(p, s.st_size, s.st_mtime_ns) for p, s in found]

        def make():
            budget = [ITEM_CAP]
            fs = [
                dict(
                    entry(ws, p, s, budget),
                    evidence=bool(is_ev(p)),
                    path=os.path.relpath(p, d) if p.startswith(d + os.sep) else os.path.relpath(p, ws),
                )
                for p, s in found
            ]
            return dict(id=it["id"], folder=os.path.relpath(d, ws), files=sorted(fs, key=lambda f: f["path"]))

        refs = [
            ("Plan row", it["rows"]),
            ("Block doc", docs_of.get((it["topic"], it["block"]), "")),
            ("Topic doc", docs_of.get((None, it["topic"]), "")),
        ]
        docs = []
        for label, ref in refs:
            if ref and not re.match(r"\w+://", ref) and ref not in (x["ref"] for x in docs):
                docs.append(dict(label=label, ref=ref, file=doc_file(ref)))
        it["detail"] = dict(
            file=emit("item:" + it["id"], [it["id"], d, ev, parts], make),
            docs=docs,
            evidence=sum(1 for p, _ in found if is_ev(p)),
            artifacts=sum(1 for p, _ in found if not is_ev(p)),
        )
    for f in os.listdir(out):
        gone = os.path.join(out, f)
        # a file newer than this build is another session's, for an item this one has not read
        with contextlib.suppress(FileNotFoundError):
            if f not in keep and not f.endswith(".tmp") and os.path.getmtime(gone) < start:
                os.remove(gone)
                index.pop(f, None)
    tmp = os.path.join(out, f"index.json.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(index, f)
    os.replace(tmp, os.path.join(out, "index.json"))
