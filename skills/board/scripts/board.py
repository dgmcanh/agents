#!/usr/bin/env -S uv run --script
"""The work board: <root>/board.db holds every topic, block, item and log line; the folders hold only run files.
Usage: board.py [--root DIR] ls|find|show|topic|add|mv|log|land|prs|view|url|json|check|compact|rm|migrate ... (board.py -h for the arguments)"""

import argparse
import datetime
import glob
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boardq  # noqa: E402
import boarddetail  # noqa: E402
from boardq import ITEM_KEYS, KINDS, OPEN, RESERVED, STATUSES  # noqa: E402


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def age(it):
    """Whole days since the item's last status change, or None when `since` holds no date."""
    try:
        return (datetime.date.today() - datetime.date.fromisoformat(it.get("since", "")[:10])).days
    except ValueError:
        return None


def holds_proof(path):
    """True for a file, or a folder with a file at any depth; dot files do not count."""
    proof = lambda f: not f.startswith(".")
    return (os.path.isfile(path) and proof(os.path.basename(path))) or any(
        proof(f) for _, _, files in os.walk(path) for f in files
    )


def has_evidence(d, it):
    """True when the item folder's evidence/ holds proof, or `evidence:` names proof outside the folder and no parked prompt."""
    return holds_proof(os.path.join(d, "evidence")) or links_proof(d, it)


def links_proof(d, it):
    """True when `evidence:` names proof outside the item folder that is not a parked prompt."""
    linked = it.get("evidence", "").partition("#")[0]
    target = os.path.normpath(os.path.join(d, linked)) if linked else ""
    return bool(
        target
        and not linked.endswith(".prompt.md")
        and not (d + os.sep).startswith(target + os.sep)
        and holds_proof(target)
    )


def item_relative(root, d, evidence):
    """The `evidence:` path relative to the item folder d; a path inside the workspace that resolves only from the cwd is rewritten."""
    path, hash_, anchor = evidence.partition("#")
    norm = os.path.normpath(path) if path else "."
    from_item = norm == "." or os.path.isabs(path) or os.path.exists(os.path.normpath(os.path.join(d, path)))
    real = os.path.realpath(path)
    homes = [
        h
        for h in (os.path.dirname(os.path.dirname(os.path.abspath(root))), os.path.abspath(root))
        if real.startswith(os.path.realpath(h) + os.sep)
    ]
    if from_item or not os.path.exists(path) or not homes:
        return evidence
    # the target from the logical home it sits in keeps the row free of this machine's folders
    tries = [os.path.relpath(os.path.join(h, os.path.relpath(real, os.path.realpath(h))), d) for h in homes]
    tries += [os.path.relpath(real, os.path.realpath(d)), os.path.relpath(os.path.abspath(path), d)]
    found = [rel for rel in tries if os.path.realpath(os.path.normpath(os.path.join(d, rel))) == real]
    return min(found, key=len) + hash_ + anchor if found else evidence


def root(args):
    if args.root:
        return os.path.abspath(args.root)
    if os.environ.get("BOARD"):
        return os.path.abspath(os.environ["BOARD"])
    d = os.getcwd()
    while True:
        if os.path.isdir(os.path.join(d, ".workspace", "board")):
            return os.path.join(d, ".workspace", "board")
        parent = os.path.dirname(d)
        if parent == d:
            sys.exit("no .workspace/board above the cwd; pass --root or set BOARD")
        d = parent


def db(root, write=False):
    """The board's connection; a read on a board with no database yet gets an empty one in memory."""
    path = os.path.join(root, "board.db")
    if write:
        os.makedirs(root, exist_ok=True)
        return boardq.connect(path, create=True)
    return boardq.connect(path) if os.path.exists(path) else boardq.connect(":memory:", create=True)


def folder(root, it):
    return os.path.join(root, "artifacts", *it["path"].split("/"))


def find(conn, ref):
    """Resolves <id>, or the older <block>/<id>, <topic>/<id> and <topic>/<block>/<id> forms; an id is unique across the board."""
    items = boardq.items(conn)
    # An id may hold a slash, such as a branch name, so the whole ref is tried as an id first.
    iid = ref
    hits = [it for it in items if it["id"] == ref]
    if not hits:
        *scope, iid = ref.split("/")
        hits = [
            it
            for it in items
            if it["id"] == iid and all(x in (it["topic"], it["block"], it["block_folder"]) for x in scope if x)
        ]
    if len(hits) != 1:
        sys.exit(
            f"{ref}: {'not on the board' if not hits else 'in more than one block: ' + ', '.join(f'{it["topic"]}/{it["block"]}/{iid}' for it in hits)}"
        )
    return hits[0]


def session():
    """The Claude Code session id, the owner of a move made without --owner."""
    return os.environ.get("CLAUDE_CODE_SESSION_ID") or None


def checked(status, reason):
    """The stored status and reason, or an exit naming the allowed values."""
    s = boardq.status(status)
    if s is None:
        sys.exit(f"{status}: not a status; one of {', '.join(STATUSES)}")
    r = " ".join((reason or "").replace("-", " ").split()).lower()
    if r not in STATUSES[s]:
        sys.exit(
            f"{reason}: not a reason of {s}; "
            + ("none" if STATUSES[s] == ("",) else "none or " + ", ".join(x for x in STATUSES[s] if x))
        )
    return s, r


def add_log(conn, it, status, reason, owner, note, at=None):
    conn.execute(
        "insert into log (topic, block, item, at, status, reason, owner, note) values (?, ?, ?, ?, ?, ?, ?, ?)",
        (it["topic"], it["block"], it["id"], at or now(), status, reason, owner or "", note or ""),
    )


def set_status(root, conn, it, status, reason=None, owner=None, note="", pr=None, evidence=None, drop_pr=()):
    status, reason = checked(status, reason)
    if missing := [u for u in drop_pr if u not in it.get("pr", "").split()]:
        sys.exit(f"{it['id']}: no such pull request on the item: {' '.join(missing)}")
    if evidence:
        it["evidence"] = item_relative(root, folder(root, it), evidence)
    if status == "done" and not reason and not has_evidence(folder(root, it), it):
        sys.exit(
            f"{it['id']}: done needs its proof first, a file under {os.path.join(folder(root, it), 'evidence')}/ "
            "or an evidence: path that exists; or a --reason when it will not be done"
        )
    it.update(status=status, reason=reason, since=now())
    if owner is not None:
        it["owner"] = owner
    if pr:
        it["pr"] = " ".join(dict.fromkeys(it.get("pr", "").split() + [pr]))
    if drop_pr:
        it["pr"] = " ".join(u for u in it["pr"].split() if u not in drop_pr)
    conn.execute(
        "update item set status = ?, reason = ?, since = ?, owner = ?, pr = ?, evidence = ? where topic = ? and block = ? and id = ?",
        (status, reason, it["since"], it["owner"], it["pr"], it["evidence"], it["topic"], it["block"], it["id"]),
    )
    add_log(conn, it, status, reason, it["owner"], note, it["since"])
    if status == "done":
        unblocked(conn, it["id"])


def unblocked(conn, done_id):
    """Print each item on hold whose current hold names the id that just went done."""
    named = re.compile(rf"(?<![\w.-]){re.escape(done_id)}(?![\w-]|\.\w)")
    rows = conn.execute(
        "select i.topic, i.block, i.id, l.note from item i join log l on l.topic = i.topic and l.block = i.block "
        "and l.item = i.id where i.status = 'on hold' and i.id != ? and l.rowid > (select coalesce(max(o.rowid), 0) "
        "from log o where o.topic = i.topic and o.block = i.block and o.item = i.id and o.status != 'on hold')",
        (done_id,),
    )
    for topic, block, iid in dict.fromkeys((t, b, i) for t, b, i, n in rows if named.search(n)):
        print(
            f"unblocked: {iid} ({topic}/{block or '-'}) is on hold naming {done_id}; move it on or log why it still waits"
        )


def shown(s):
    """A status or reason as one word, for the `ls` column `status/reason`."""
    return s.replace(" ", "-")


def line(it):
    days = age(it)
    return (
        f"{shown(it['status']) + ('/' + shown(it['reason']) if it['reason'] else ''):18} {'?' if days is None else f'{days}d':>4} {it['topic']:14} "
        f"{it['id']:10} {it['kind']:7} {it['title'][:90]}  {it['owner']}"
    ).rstrip()


def cmd_ls(root, conn, args):
    hidden = 0
    status_ = args.status and boardq.status(args.status)
    if args.status and not status_:
        sys.exit(f"{args.status}: not a status; one of {', '.join(STATUSES)}")
    for it in boardq.items(conn, args.topic, status_, args.kind):
        if args.stale is not None:
            days = age(it)
            if it["status"] not in OPEN or (days is not None and days < args.stale):
                continue
        elif not args.all and not args.status and it["status"] == "done":
            hidden += 1
            continue
        print(line(it))
    if hidden:
        print(f"({hidden} done hidden; --all shows them)")
    bad = faults(root, conn)[0]
    if bad:
        print(f"(check fails: {len(bad)}; board.py check lists them)")


def cmd_find(root, conn, args):
    words = [w.lower() for w in args.words]
    for it in boardq.dump(conn):
        text = (" ".join(str(v) for v in it.values() if isinstance(v, str)) + " " + " ".join(it["log"])).lower()
        if all(w in text for w in words):
            print(line(it))


def cmd_show(root, conn, args):
    it = find(conn, args.id)
    d = folder(root, it)
    files = sorted(
        os.path.relpath(os.path.join(p, n), d) + ("/" if os.path.isdir(os.path.join(p, n)) else "")
        for p in (d, os.path.join(d, "evidence"))
        if os.path.isdir(p)
        for n in os.listdir(p)
    )
    print(f"topic: {it['topic']}\nblock: {it['block']}")
    print("".join(f"{k}: {it[k]}\n" for k in ITEM_KEYS), end="")
    print(f"folder: {os.path.relpath(os.path.realpath(d), os.path.realpath(os.getcwd()))}")
    print(f"files: {' '.join(files) or 'none, the folder is made when the first file lands'}\n")
    print("".join(f"- {boardq.log_line(r)}\n" for r in boardq.log(conn, it)), end="")


def cmd_topic(root, conn, args):
    row = conn.execute("select id, title, docs, jira from topic where id = ?", (args.topic,)).fetchone()
    if not row:
        sys.exit(f"{args.topic}: not a topic on the board")
    print("".join(f"{k}: {row[k]}\n" for k in ("id", "title", "docs", "jira")), end="")
    for b in conn.execute("select id, title, folder from block where topic = ? order by id", (args.topic,)):
        print(f"block: {b['id']} ({b['folder']}) {b['title']}")


def cmd_add(root, conn, args):
    if args.id is None:  # add <topic> <id>: a ticket, on the topic with no block
        args.block, args.id = "", args.block
    for name in (args.topic, args.block, args.id):
        if name in RESERVED:
            sys.exit(f"{name}: a reserved folder name")
    conn.execute("begin immediate")
    one = lambda q, *a: conn.execute(q, a).fetchone()
    taken = one("select topic, block from item where id = ?", args.id)
    if taken:
        sys.exit(
            f"{args.id} exists on {taken[0]}"
            + (f"/{taken[1]}" if taken[1] else "")
            + "; an id is unique across the board"
        )
    if args.block and one("select 1 from item where topic = ? and block = '' and id = ?", args.topic, args.block):
        sys.exit(f"{args.block} is an item on {args.topic}, not a block")
    known = args.block and one(
        "select id, folder from block where topic = ? and (id = ? or folder = ?)", args.topic, args.block, args.block
    )
    folder_ = known[1] if known else args.block
    if known:
        args.block = known[0]
    if not args.block and one(
        "select 1 from block where topic = ? and (id = ? or folder = ?)", args.topic, args.id, args.id
    ):
        sys.exit(f"{args.id} is a block on {args.topic}; name the item inside it")
    status, reason = checked(args.status, args.reason)
    it = {k: "" for k in ITEM_KEYS}
    it.update(
        topic=args.topic,
        block=args.block,
        block_folder=folder_,
        id=args.id,
        kind=args.kind,
        title=args.title,
        status="todo",
        since=now(),
        rows=args.rows or "",
        fixes=args.fixes or "",
        size=args.size or "",
        jira=args.jira or "",
        evidence=args.evidence or "",
        pr=args.pr or "",
        owner=args.owner or "",
    )
    it["path"] = "/".join(x for x in (args.topic, folder_, args.id) if x)
    it["evidence"] = item_relative(root, folder(root, it), it["evidence"])
    if status == "done" and not reason and not has_evidence(folder(root, it), it):
        sys.exit(f"{args.id}: an item added as done needs --evidence <path> to proof that exists, or a --reason")
    with conn:
        conn.execute("insert or ignore into topic (id, title) values (?, ?)", (args.topic, args.topic))
        if args.block:
            conn.execute(
                "insert or ignore into block (topic, id, title, folder) values (?, ?, ?, ?)",
                (args.topic, args.block, args.block, args.block),
            )
        conn.execute(
            f"insert into item (topic, block, {', '.join(ITEM_KEYS)}) values ({', '.join('?' * (len(ITEM_KEYS) + 2))})",
            (args.topic, args.block, *(it[k] for k in ITEM_KEYS)),
        )
        at_todo = status == "todo" and not reason
        add_log(conn, it, "todo", "", "", "added" + (f": {args.note}" if args.note and at_todo else ""), it["since"])
        if not at_todo:
            set_status(root, conn, it, status, reason, args.owner or session(), args.note or "")
    print(it["path"])
    page(root, conn)


def cmd_mv(root, conn, args):
    conn.execute("begin immediate")  # the read below and the write must see one state
    it = find(conn, args.id)
    with conn:
        set_status(
            root,
            conn,
            it,
            args.status,
            args.reason,
            args.owner or session(),
            args.note or "",
            args.pr,
            args.evidence,
            args.drop_pr,
        )
    page(root, conn)


def cmd_log(root, conn, args):
    conn.execute("begin immediate")
    it = find(conn, args.id)
    with conn:
        add_log(conn, it, it["status"], it["reason"], args.owner or session() or it["owner"], args.note)


def cmd_rename(root, conn, args):
    if args.new in RESERVED:
        sys.exit(f"{args.new}: a reserved folder name")
    conn.execute("begin immediate")
    it = find(conn, args.id)
    if taken := conn.execute("select topic, block from item where id = ?", (args.new,)).fetchone():
        sys.exit(f"{args.new} exists on {'/'.join(x for x in taken if x)}; an id is unique across the board")
    old_dir = folder(root, it)
    new_dir = os.path.join(
        root, "artifacts", *(x for x in (it["topic"], it["block_folder"]) if x), *args.new.split("/")
    )
    if os.path.exists(new_dir):
        sys.exit(f"{new_dir}: a folder is already there")
    key = (it["topic"], it["block"], it["id"])
    jira = args.jira if args.jira is not None else it["jira"]
    with conn:
        conn.execute(
            "update item set id = ?, jira = ? where topic = ? and block = ? and id = ?", (args.new, jira, *key)
        )
        conn.execute("update log set item = ? where topic = ? and block = ? and item = ?", (args.new, *key))
        conn.execute("update item set fixes = ? where fixes = ?", (args.new, it["id"]))
        it["id"] = args.new
        add_log(conn, it, it["status"], it["reason"], args.owner or session() or it["owner"], f"renamed from {key[2]}")
        if os.path.isdir(old_dir):  # inside the transaction, so a failed move rolls the rows back
            os.makedirs(os.path.dirname(new_dir), exist_ok=True)
            os.rename(old_dir, new_dir)
            for _ in range(key[2].count("/")):
                old_dir = os.path.dirname(old_dir)
                if not os.listdir(old_dir):
                    os.rmdir(old_dir)
    print("/".join(x for x in (it["topic"], it["block_folder"], args.new) if x))
    page(root, conn)


def land(root, conn, it, sha):
    conn.execute(
        "update item set landed = ? where topic = ? and block = ? and id = ?", (sha, it["topic"], it["block"], it["id"])
    )
    if it["status"] == "done" or "in review" not in STATUSES:
        add_log(conn, it, it["status"], it["reason"], it["owner"], f"landed {sha}")
    else:
        set_status(root, conn, it, "in review", "testing", note=f"landed {sha}")


def cmd_land(root, conn, args):
    conn.execute("begin immediate")
    with conn:
        for ref in args.ids:
            land(root, conn, find(conn, ref), args.sha)
    page(root, conn)


def pr_state(url):
    """gh's state, mergedAt and mergeCommit of one pull request, or None when gh cannot answer."""
    try:
        r = subprocess.run(
            ["gh", "pr", "view", url, "--json", "state,mergedAt,mergeCommit"], capture_output=True, text=True
        )
        return json.loads(r.stdout) if r.returncode == 0 else None
    except OSError, ValueError:
        return None


def waiting(conn):
    """The items at `in review` with no reason and a pull request: what `prs` looks at."""
    return [it for it in boardq.items(conn, status_="in review") if not it["reason"] and it["pr"]]


def cmd_prs(root, conn, args):
    ready = []
    for it in waiting(conn):
        urls = it["pr"].split()
        ref = "/".join(x for x in (it["topic"], it["block"], it["id"]) if x)
        states = {url: pr_state(url) for url in urls}
        unread = [url for url, s in states.items() if s is None]
        closed = [url for url, s in states.items() if s and s.get("state") == "CLOSED"]
        if unread:
            print(f"warn {ref}: gh could not read {' '.join(unread)}")
        elif closed:
            print(f"{ref}: closed unmerged, needs a ruling: {' '.join(closed)}")
        elif all(s.get("state") == "MERGED" for s in states.values()):
            last = max(states.values(), key=lambda s: s.get("mergedAt") or "")
            ready.append((ref, it, (last.get("mergeCommit") or {}).get("oid"), urls))
    conn.execute("begin immediate")
    with conn:
        fresh = {(it["topic"], it["block"], it["id"]): it for it in waiting(conn)}
        for ref, it, sha, urls in ready:
            it = fresh.get((it["topic"], it["block"], it["id"]))
            if not sha:
                print(f"warn {ref}: merged, but gh gave no merge commit")
            elif it and it["pr"].split() == urls:
                land(root, conn, it, sha)
                if has_evidence(folder(root, it), it):
                    set_status(root, conn, it, "done", note=f"every PR merged, landed {sha}; proof found")
                    print(f"{ref}: every PR merged, landed {sha}, done on its proof")
                else:
                    print(f"{ref}: every PR merged, landed {sha}")
    page(root, conn)


def cmd_view(root, conn, args):
    page(root, conn)


def page(root, conn):
    """Writes board.html at the workspace root, the read-only kanban of the board; a board outside .workspace gets none."""
    if os.path.basename(os.path.dirname(root)) != ".workspace":
        return
    site = os.path.join(root, ".jira-site")
    here = os.path.dirname(os.path.abspath(__file__))
    if conn.in_transaction:
        conn.commit()
    data = dict(
        root=root,
        jira=open(site, encoding="utf-8").read().strip() if os.path.exists(site) else "",
        statuses=list(STATUSES),
        open=OPEN,
        items=boardq.dump(conn),
    )
    boarddetail.build(root, conn, data["items"], folder)
    template = open(os.path.join(here, "..", "assets", "board.html"), encoding="utf-8").read()
    html = template.replace("__BOARD_DATA__", json.dumps(data).replace("</", "<\\/"))
    out = os.path.join(os.path.dirname(os.path.dirname(root)), "board.html")
    if os.path.exists(out) and open(out, encoding="utf-8").read() == html:
        return
    tmp = f"{out}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(html)
    os.replace(tmp, out)


def cmd_url(root, conn, args):
    if os.path.basename(os.path.dirname(root)) != ".workspace":
        sys.exit(f"{root}: board.html exists only for a board under .workspace/")
    if args.topic and not boardq.items(conn, args.topic):
        sys.exit(f"{args.topic}: no item on that topic")
    page(root, conn)
    query = urllib.parse.urlencode(
        [
            (k, v)
            for k, v in (
                ("topic", args.topic),
                ("q", args.q),
                ("defects", "1" if args.defects else ""),
                ("closed", "1" if args.closed else ""),
            )
            if v
        ]
    )
    print(pathlib.Path(os.path.dirname(os.path.dirname(root)), "board.html").as_uri() + ("?" + query if query else ""))


def cmd_json(root, conn, args):
    json.dump(boardq.dump(conn), sys.stdout, indent=1)
    print()


def dirs(path):
    return sorted(f for f in os.listdir(path) if not f.startswith(".") and os.path.isdir(os.path.join(path, f)))


MB = 1 << 20
CACHES = (".terraform", "Code Cache", "Cache_Data", "GPUCache")
BIG_FILE, BIG_FOLDER = 20 * MB, 200 * MB
PACKED = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".mp4",
    ".webm",
    ".pdf",
    ".zip",
    ".gz",
    ".tgz",
    ".xz",
    ".bz2",
    ".7z",
    ".zst",
    ".woff",
    ".woff2",
}


def scopes(root, its):
    """Each item, block and topic folder with the items whose state decides it: the item, the block's items, the topic's items."""
    art, out = os.path.join(root, "artifacts"), {}
    for it in its:
        out.setdefault(folder(root, it), []).append(it)
        out.setdefault(os.path.join(art, it["topic"]), []).append(it)
        if it["block"]:
            out.setdefault(os.path.join(art, it["topic"], it["block_folder"] or it["block"]), []).append(it)
    return out


def scope_of(path, scoped, art):
    while path not in scoped and len(path) > len(art):
        path = os.path.dirname(path)
    return path if path in scoped else None


def faults(root, conn):
    """(faults, warnings) of the whole board: what `check` prints. The rows first, then the folders under the root."""
    bad, warns = [], []
    its = boardq.items(conn)
    refs = {(it["topic"], it["block"], it["id"]) for it in its}
    # an id holding a slash, such as a branch name, nests its folder under its first part
    lead = {(t, b, i.split("/")[0]) for t, b, i in refs if "/" in i}
    for it in its:
        ref = it["path"]
        if it["status"] not in STATUSES:
            bad.append(f"{ref}: status {it['status']!r} is not one of {', '.join(STATUSES)}")
        elif it["reason"] not in STATUSES[it["status"]]:
            bad.append(
                f"{ref}: reason {it['reason']!r} is not one of {', '.join(repr(x) for x in STATUSES[it['status']])} for {it['status']}"
            )
        if it["kind"] not in KINDS:
            bad.append(f"{ref}: kind {it['kind']!r} is not one of {', '.join(KINDS)}")
        if it["evidence"].partition("#")[0].endswith(".prompt.md"):
            bad.append(f"{ref}: evidence: points at a parked prompt, which is never evidence")
        if it["status"] == "done" and not it["reason"] and not has_evidence(folder(root, it), it):
            bad.append(f"{ref}: done with no reason, no evidence/ and no evidence: path that exists")
        if it["fixes"] and it["fixes"] not in {r[2] for r in refs}:
            warns.append(f"warn {ref}: fixes {it['fixes']}, which is not on the board")
    if not os.path.isdir(root):
        return bad, warns
    topics = {r[0] for r in conn.execute("select id from topic")}
    blocks = {(r[0], r[2] or r[1]): r[1] for r in conn.execute("select topic, id, folder from block")}

    art = os.path.join(root, "artifacts")
    nested = "an artifacts/ folder inside artifacts/; its files go one level up"
    shared = ("runs", "evidence")

    def inside(rel, path):
        if "artifacts" in dirs(path):
            bad.append(f"{rel}/artifacts: {nested}")

    for name in dirs(root):
        if name != "artifacts":
            bad.append(f"{name}: the board root holds only board.db, .jira-site and artifacts/")
    for topic in dirs(art) if os.path.isdir(art) else []:
        if topic not in topics:
            bad.append(f"{topic}: a folder with no topic row")
            continue
        for name in dirs(os.path.join(art, topic)):
            rel = f"{topic}/{name}"
            if name == "artifacts":
                bad.append(f"{rel}: {nested}")
            elif (topic, name) in blocks:
                bid = blocks[(topic, name)]
                for sub in dirs(os.path.join(art, topic, name)):
                    if sub == "artifacts":
                        bad.append(f"{rel}/{sub}: {nested}")
                    elif (topic, bid, sub) in refs or (topic, bid, sub) in lead:
                        inside(f"{rel}/{sub}", os.path.join(art, topic, name, sub))
                    elif sub not in shared:
                        warns.append(f"warn {rel}/{sub}: a folder under a block with no item row")
            elif (topic, "", name) in refs:
                inside(rel, os.path.join(art, topic, name))
            elif name not in shared:
                warns.append(f"warn {rel}: a folder under a topic with no block or item row")

    scoped, sizes = scopes(root, its), {}
    for d, subs, files in os.walk(art):
        for sub in [x for x in subs if x in CACHES]:
            bad.append(
                f"{os.path.relpath(os.path.join(d, sub), art)}: a cache folder, re-creatable and never evidence; delete it"
            )
            subs.remove(sub)
        owner = scope_of(d, scoped, art)
        for f in files:
            n = os.lstat(os.path.join(d, f)).st_size
            if n > BIG_FILE:
                warns.append(
                    f"warn {os.path.relpath(os.path.join(d, f), art)}: {n // MB} MB, over the 20 MB a file may hold; keep a summary or a sample"
                )
            if owner:
                sizes[owner] = sizes.get(owner, 0) + n
    for d, n in sorted(sizes.items()):
        if n > BIG_FOLDER:
            warns.append(f"warn {os.path.relpath(d, art)}: {n // MB} MB, over the 200 MB a folder may hold")
    return bad, warns


def cmd_compact(root, conn, args):
    """Compresses each file over 1 MB whose item, block or topic is all done --days ago, unless a doc or an evidence: path names it."""
    from compression import zstd

    art = os.path.join(root, "artifacts")
    its = boardq.items(conn)
    docs = os.path.join(os.path.dirname(os.path.dirname(root)), "docs")
    linked = urllib.parse.unquote(
        "\n".join(
            pathlib.Path(p).read_text(encoding="utf-8", errors="ignore")
            for p in glob.glob(os.path.join(docs, "**", "*.md"), recursive=True)
            if os.path.isfile(p)
        )
    )
    pinned = {
        os.path.normpath(os.path.join(folder(root, it), it["evidence"].partition("#")[0])).lower()
        for it in its
        if it["evidence"]
    }

    def old(it):
        days = age(it)
        return it["status"] == "done" and days is not None and days >= args.days

    scoped, saved, count = scopes(root, its), 0, 0
    for d, _, files in os.walk(art):
        owner = scope_of(d, scoped, art)
        if not owner or not all(old(it) for it in scoped[owner]):
            continue
        for f in files:
            p, tmp = os.path.join(d, f), os.path.join(d, f) + ".zst.tmp"
            rel, st = os.path.relpath(p, art), os.lstat(p)
            if (
                st.st_size <= MB
                or os.path.islink(p)
                or os.path.splitext(f)[1].lower() in PACKED
                or f.endswith(".zst.tmp")
                or os.path.lexists(p + ".zst")
                or os.path.lexists(tmp)
                or any(p.lower() == x or p.lower().startswith(x + os.sep) for x in pinned)
                or rel in linked
            ):
                continue
            if args.dry_run:
                print(f"would try {rel} ({st.st_size // MB} MB)")
                continue
            with open(tmp, "xb") as raw:
                try:
                    with open(p, "rb") as src, zstd.ZstdFile(raw, "wb", level=10) as dst:
                        while chunk := src.read(MB):
                            dst.write(chunk)
                    raw.flush()
                    os.fsync(raw.fileno())
                except BaseException:
                    os.remove(tmp)
                    raise
            if os.path.getsize(tmp) > st.st_size * 0.9:
                os.remove(tmp)
                continue
            os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
            os.replace(tmp, p + ".zst")
            fd = os.open(d, os.O_RDONLY)
            os.fsync(fd)
            os.close(fd)
            os.remove(p)
            saved, count = saved + st.st_size - os.path.getsize(p + ".zst"), count + 1
            print(f"{rel}.zst: {st.st_size // MB} MB -> {os.path.getsize(p + '.zst') // MB} MB")
    if not args.dry_run:
        print(f"compacted {count} files, {saved // MB} MB saved")


def cmd_check(root, conn, args):
    bad, warns = faults(root, conn)
    for line_ in warns + bad:
        print(line_)
    sys.exit(1 if bad else 0)


BINARY_MAGIC = (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\x7fELF")
SHOTS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


def holds_scope(path, scoped):
    """True when path is an item or block folder, or holds one, such as an id with a slash."""
    return any(k == path or k.startswith(path + os.sep) for k in scoped)


def cmd_prune(root, conn, args):
    """Moves to the Trash the screenshots, large binaries and scratch folders of work done --days ago, unless named or the only proof."""
    art, its = os.path.join(root, "artifacts"), boardq.items(conn)
    ws = os.path.dirname(os.path.dirname(os.path.abspath(root)))
    sources = glob.glob(os.path.join(ws, "docs", "**", "*.md"), recursive=True)
    sources += glob.glob(os.path.join(ws, ".claude", "**", "*.md"), recursive=True) + glob.glob(
        os.path.join(ws, "*.md")
    )
    text = urllib.parse.unquote(
        "\n".join(pathlib.Path(p).read_text(encoding="utf-8", errors="ignore") for p in sources if os.path.isfile(p))
    )
    linked = {m.rstrip("/") for m in re.findall(r"artifacts/([^\s)\]\"'`>#]+)", text)}
    names = set(re.findall(r"[\w.-]+\.(?:png|jpe?g|gif|webp)", text, re.I))
    pinned = [
        os.path.normpath(os.path.join(folder(root, it), it["evidence"].partition("#")[0]))
        for it in its
        if it["evidence"]
    ]
    pinned += [os.path.join(art, x) for x in linked]

    def kept(p):
        return any(p == x or p.startswith(x + os.sep) or x.startswith(p + os.sep) for x in pinned)

    def old(it):
        days = age(it)
        return it["status"] == "done" and days is not None and days >= args.days

    scoped, take = scopes(root, its), []
    for d, dirs, files in os.walk(art):
        owner = scope_of(d, scoped, art)
        if not owner or not all(old(it) for it in scoped[owner]):
            continue
        for sub in [x for x in dirs if x.startswith("scratch-") and not holds_scope(os.path.join(d, x), scoped)]:
            dirs.remove(sub)
            if not kept(os.path.join(d, sub)):
                take.append(os.path.join(d, sub))
        for f in files:
            p = os.path.join(d, f)
            if os.path.islink(p) or kept(p):
                continue
            if os.path.splitext(f)[1].lower() in SHOTS and f not in names:
                take.append(p)
            elif os.path.getsize(p) > BIG_FILE:
                with open(p, "rb") as fh:
                    if fh.read(4) in BINARY_MAGIC:
                        take.append(p)

    # an item keeps every file it would lose when nothing else proves it
    for it in its:
        d = folder(root, it)
        gone = [p for p in take if p.startswith(d + os.sep)]
        ev = os.path.join(d, "evidence")
        left = [
            os.path.join(dp, f)
            for dp, _, fs in os.walk(ev)
            for f in fs
            if not f.startswith(".")
            and not any(os.path.join(dp, f) == g or os.path.join(dp, f).startswith(g + os.sep) for g in gone)
        ]
        if gone and not left and not links_proof(d, it) and it["status"] == "done" and not it["reason"]:
            take = [p for p in take if p not in gone]

    base = os.environ.get("BOARD_TRASH") or os.path.expanduser("~/.Trash")
    if args.yes and take:
        os.makedirs(base, exist_ok=True)
        trash = tempfile.mkdtemp(prefix=f"board-prune-{datetime.datetime.now():%Y-%m-%d-%H%M%S}-", dir=base)
    size = 0
    for p in take:
        rel = os.path.relpath(p, art)
        n = (
            sum(os.lstat(os.path.join(dp, f)).st_size for dp, _, fs in os.walk(p) for f in fs)
            if os.path.isdir(p)
            else os.path.getsize(p)
        )
        size += n
        if args.yes:
            os.makedirs(os.path.dirname(os.path.join(trash, rel)), exist_ok=True)
            shutil.move(p, os.path.join(trash, rel))
        print(f"{'moved' if args.yes else 'would move'} {rel} ({n // 1024} KB)")
    print(
        f"{'moved' if args.yes else 'would move'}: {len(take)} entries, {size // MB} MB"
        + (f", to {trash}" if args.yes and take else "")
    )

    by_topic = {}
    for it in its:
        by_topic.setdefault(it["topic"], []).append(it)
    for t, group in sorted(by_topic.items()):
        if (
            all(old(it) for it in group)
            and not os.path.isdir(os.path.join(ws, "docs", t))
            and not any(x == t or x.startswith(t + "/") for x in linked)
        ):
            print(f"idle topic {t}")


def cmd_rm(root, conn, args):
    if not conn.execute("select 1 from topic where id = ?", (args.topic,)).fetchone():
        sys.exit(f"{args.topic}: not a topic on the board")
    with conn:
        for table in ("log", "item", "block", "topic"):
            conn.execute(f"delete from {table} where {'id' if table == 'topic' else 'topic'} = ?", (args.topic,))
    d = os.path.join(root, "artifacts", args.topic)
    print(f"{args.topic}: rows deleted" + (f"; its folder {d} is left for you to remove" if os.path.isdir(d) else ""))
    page(root, conn)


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
LOG = re.compile(r"^- (?:(\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?) )?(.*)$")


def ruling(note):
    """The done reason of a dropped item, from the words of its dropped log line."""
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


def mapped(word, note):
    """(status, reason) of a markdown log line's status word, or None when the word was no status."""
    if word not in MAP:
        return None
    status, reason = MAP[word]
    return status, ruling(note) if reason is None else reason


def read_md(path):
    """Splits a markdown board file into (meta, body): meta is the key: value lines between the first two --- lines."""
    text = open(path, encoding="utf-8").read()
    meta, body = {}, text
    if text.startswith("---\n"):
        head, _, body = text[4:].partition("\n---\n")
        for line_ in head.splitlines():
            key, sep, value = line_.partition(":")
            if sep:
                meta[key.strip()] = value.strip()
    return meta, body


WORD = re.compile(r"^(\S+?)(?: \(([^)]*)\))?(?::\s*(.*))?$")


def parse_log(body):
    """Each `- ` line as (at, status, reason, owner, note); a line with no date, or a word that is no status, keeps its text in the note."""
    out = []
    for line_ in body.splitlines():
        m = LOG.match(line_)
        if not m:
            continue
        at, rest = m.group(1) or "", m.group(2)
        w = WORD.match(rest)
        sr = mapped(w.group(1), w.group(3) or "") if at and w else None
        out.append((at, sr[0], sr[1], w.group(2) or "", w.group(3) or "") if sr else (at, "", "", "", rest))
    return out


def moved_evidence(ev, old_dir, new_dir, moves):
    """The `evidence:` path of an item after the renames: the same target, relative to the item's new folder."""
    rel, _, anchor = ev.partition("#")
    if not rel:
        return ev
    target = os.path.normpath(os.path.join(old_dir, rel))
    for a, b in moves.items():
        if target == a or target.startswith(a + os.sep):
            target = b + target[len(a) :]
    out = target if os.path.isabs(rel) else os.path.relpath(target, new_dir)
    return ev if out == os.path.normpath(rel) else out + ("#" + anchor if anchor else "")


def cmd_migrate(root, conn, args):
    db_path = os.path.join(root, "board.db")
    if os.path.exists(db_path):
        sys.exit(f"{db_path} exists; migrate runs once, on a markdown board with no database")
    tmp = f"{db_path}.{os.getpid()}.tmp"
    conn = boardq.connect(tmp, create=True)
    found = []  # (topic, block folder, id, meta, body, item dir)
    paths = glob.glob(os.path.join(root, "*", "*", "item.md")) + glob.glob(os.path.join(root, "*", "*", "*", "item.md"))
    for path in sorted(paths):
        rel = os.path.relpath(path, root).split(os.sep)
        if any(x in RESERVED for x in rel[:-1]):
            continue
        meta, body = read_md(path)
        found.append(
            (rel[0], rel[1] if len(rel) == 4 else "", meta.get("id", rel[-2]), meta, body, os.path.dirname(path))
        )
    counts = {}
    for topic, bf, iid, *_ in found:
        counts[iid] = counts.get(iid, 0) + 1
    renamed = {(topic, bf, iid): f"{topic}.{iid}" for topic, bf, iid, *_ in found if counts[iid] > 1}
    again = {}
    for new in renamed.values():
        again[new] = again.get(new, 0) + 1
    for key, new in list(renamed.items()):
        if again[new] > 1:
            renamed[key] = f"{key[0]}.{key[1]}.{key[2]}"
    moves = {
        d: os.path.join(os.path.dirname(d), new)
        for topic, bf, iid, _, _, d in found
        for new in [renamed.get((topic, bf, iid))]
        if new
    }
    blocks = {}
    with conn:
        for path in glob.glob(os.path.join(root, "*", "topic.md")):
            meta = read_md(path)[0]
            topic = os.path.basename(os.path.dirname(path))
            conn.execute(
                "insert or replace into topic (id, title, docs, jira) values (?, ?, ?, ?)",
                (topic, meta.get("title", topic), meta.get("docs", ""), meta.get("jira", "")),
            )
        for path in glob.glob(os.path.join(root, "*", "*", "block.md")):
            meta = read_md(path)[0]
            topic, folder_ = path.split(os.sep)[-3], os.path.basename(os.path.dirname(path))
            if folder_ in RESERVED or topic in RESERVED:
                continue
            bid = meta.get("id") or folder_
            blocks[(topic, folder_)] = bid
            conn.execute("insert or ignore into topic (id, title) values (?, ?)", (topic, topic))
            conn.execute(
                "insert or replace into block (topic, id, title, docs, jira, folder) values (?, ?, ?, ?, ?, ?)",
                (topic, bid, meta.get("title", bid), meta.get("docs", ""), meta.get("jira", ""), folder_),
            )
        logs = 0
        for topic, bf, iid, meta, body, d in found:
            conn.execute("insert or ignore into topic (id, title) values (?, ?)", (topic, topic))
            if bf and (topic, bf) not in blocks:
                blocks[(topic, bf)] = bf
                conn.execute(
                    "insert or ignore into block (topic, id, title, folder) values (?, ?, ?, ?)", (topic, bf, bf, bf)
                )
            block = blocks[(topic, bf)] if bf else ""
            new = renamed.get((topic, bf, iid), iid)
            status, reason = mapped(meta.get("status", "backlog"), "") or ("todo", "")
            lines = parse_log(body)
            if meta.get("status") == "dropped":
                reason = ruling(next((n for a, s, r, o, n in reversed(lines) if s == "done" and r), ""))
            fixes = meta.get("fixes", "")
            fixes = renamed.get(next((k for k in renamed if k[0] == topic and k[2] == fixes), None), fixes)
            evidence = moved_evidence(meta.get("evidence", ""), d, moves.get(d, d), moves)
            it = {k: meta.get(k, "") for k in ITEM_KEYS} | dict(
                id=new, status=status, reason=reason, fixes=fixes, evidence=evidence, kind=meta.get("kind") or "item"
            )
            conn.execute(
                f"insert into item (topic, block, {', '.join(ITEM_KEYS)}) values ({', '.join('?' * (len(ITEM_KEYS) + 2))})",
                (topic, block, *(it[k] for k in ITEM_KEYS)),
            )
            for at, s, r, o, n in lines:
                conn.execute(
                    "insert into log (topic, block, item, at, status, reason, owner, note) values (?, ?, ?, ?, ?, ?, ?, ?)",
                    (topic, block, new, at, s, r, o, n),
                )
                logs += 1
            kept = [
                x for x in body.splitlines() if x.strip() and not x.startswith("- ") and not x.startswith("Links: ")
            ]
            if kept:
                print(
                    f"warn {os.path.relpath(d, root)}: {len(kept)} body line(s) that are no log line stay only in git history"
                )
    conn.close()
    os.replace(tmp, db_path)
    for topic, bf, iid, _, _, d in found:
        new = renamed.get((topic, bf, iid))
        if new and os.path.isdir(d):
            os.rename(d, os.path.join(os.path.dirname(d), new))
            print(f"{os.path.relpath(d, root)}: id {iid} is held by {counts[iid]} items, renamed to {new}")
    conn = boardq.connect(db_path)
    t = conn.execute("select count(*) from topic").fetchone()[0]
    b = conn.execute("select count(*) from block").fetchone()[0]
    print(f"migrated {t} topics, {b} blocks, {len(found)} items, {logs} log lines into {db_path}")
    page(root, conn)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", help="the board folder; default $BOARD, else .workspace/board above the cwd")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("ls", help="one line per open item with its days in status; --all for done too")
    s.add_argument("topic", nargs="?")
    s.add_argument("--status")
    s.add_argument("--kind")
    s.add_argument("--all", action="store_true")
    s.add_argument(
        "--stale",
        type=int,
        metavar="DAYS",
        help="only on hold, in progress and in review items at least DAYS in their status",
    )
    s = sub.add_parser("find", help="items whose fields or log hold every word")
    s.add_argument("words", nargs="+")
    s = sub.add_parser("topic", help="print a topic's fields and its blocks")
    s.add_argument("topic")
    s = sub.add_parser("show", help="print an item and its log")
    s.add_argument("id")
    s = sub.add_parser("add", help="create an item at todo")
    s.add_argument("topic")
    s.add_argument("block", help="the block; with no id after it, this is the id of a ticket on the topic")
    s.add_argument("id", nargs="?")
    s.add_argument("--title", required=True)
    s.add_argument("--kind", default="item", choices=KINDS)
    s.add_argument("--fixes")
    s.add_argument("--rows")
    s.add_argument("--size")
    s.add_argument("--jira")
    s.add_argument("--pr", help="the pull request url")
    s.add_argument("--status", default="todo")
    s.add_argument("--reason")
    s.add_argument("--owner")
    s.add_argument("--note")
    s.add_argument(
        "--evidence",
        help="a path to the proof, relative to the item folder, when it lives outside the item's evidence/",
    )
    s = sub.add_parser("mv", help="set the status and its reason")
    s.add_argument("id")
    s.add_argument("status")
    s.add_argument("--reason")
    s.add_argument("--owner")
    s.add_argument("--note")
    s.add_argument("--pr", help="a pull request url to add")
    s.add_argument("--drop-pr", action="append", default=[], help="a pull request url to remove; repeatable")
    s.add_argument(
        "--evidence",
        help="a path to the proof, relative to the item folder, when it lives outside the item's evidence/",
    )
    s = sub.add_parser("log", help="append a note to the item's log; the status stays")
    s.add_argument("id")
    s.add_argument("note")
    s.add_argument("--owner")
    s = sub.add_parser("rename", help="change an item's id: its log, the fixes that point at it and its folder follow")
    s.add_argument("id")
    s.add_argument("new")
    s.add_argument("--jira", help="the ticket key to set on the item")
    s.add_argument("--owner")
    s = sub.add_parser("land", help="record the commit and set in review, reason testing")
    s.add_argument("sha")
    s.add_argument("ids", nargs="+")
    sub.add_parser("prs", help="land each in review item whose pull requests all merged; list those closed unmerged")
    sub.add_parser("view", help="rebuild board.html")
    s = sub.add_parser("url", help="refresh board.html and print its file url, filtered by the arguments")
    s.add_argument("topic", nargs="?")
    s.add_argument("--q", help="the search words")
    s.add_argument("--defects", action="store_true", help="defects only")
    s.add_argument("--closed", action="store_true", help="show done")
    sub.add_parser("json", help="dump every item")
    sub.add_parser("check", help="lint the board; exit 1 on a fault")
    s = sub.add_parser(
        "compact", help="zstd-compress files over 1 MB of work done --days ago; read one back with zstd -dc"
    )
    s.add_argument("--days", type=int, default=60)
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser(
        "prune", help="move screenshots, large binaries and scratch folders of work done --days ago to the Trash"
    )
    s.add_argument("--days", type=int, default=7)
    s.add_argument("--yes", action="store_true", help="move them; with no flag only list")
    sub.add_parser("migrate", help="read a markdown board under the root into board.db, once")
    s = sub.add_parser("rm", help="delete a topic's rows; its folder is left for you")
    s.add_argument("topic")
    args = p.parse_args()
    r = root(args)
    gone = os.path.join(r, "dropped-statuses")
    if os.path.exists(gone):
        boardq.drop(open(gone, encoding="utf-8").read().split("\n"))
    conn = (
        db(r, write=args.cmd in ("add", "mv", "log", "rename", "land", "prs", "rm")) if args.cmd != "migrate" else None
    )
    globals()["cmd_" + args.cmd](r, conn, args)


if __name__ == "__main__":
    main()
