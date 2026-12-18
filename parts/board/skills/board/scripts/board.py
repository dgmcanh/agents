#!/usr/bin/env -S uv run --script
"""The work board: <root>/board.db holds every topic, block, item and log line; the folders hold only run files.
Usage: board.py [--root DIR] ls|find|show|topic|add|mv|log|land|prs|view|url|json|check|compact|rm ... (board.py -h for the arguments)"""

import argparse
import datetime
import glob
import json
import os
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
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


SWEEPS = []  # items moved to done; main sweeps them once the command has committed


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
        SWEEPS.append(it)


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
    if args.jira is not None:
        conn.execute("update topic set jira = ? where id = ?", (args.jira, args.topic))
        conn.commit()
        row = conn.execute("select id, title, docs, jira from topic where id = ?", (args.topic,)).fetchone()
    if args.rename:
        return rename_topic(root, conn, args.topic, args.rename, args.owner)
    print("".join(f"{k}: {row[k]}\n" for k in ("id", "title", "docs", "jira")), end="")
    for b in conn.execute("select id, title, folder from block where topic = ? order by id", (args.topic,)):
        print(f"block: {b['id']} ({b['folder']}) {b['title']}")


def rename_topic(root, conn, old, new, owner):
    if new in RESERVED:
        sys.exit(f"{new}: a reserved folder name")
    if conn.execute("select 1 from topic where id = ?", (new,)).fetchone():
        sys.exit(f"{new}: already a topic on the board")
    new_dir, old_dir = (os.path.join(root, "artifacts", t) for t in (new, old))
    if os.path.exists(new_dir):
        sys.exit(f"{new_dir}: a folder is already there")
    conn.execute("begin immediate")
    ids = {
        r[0]: new + r[0][len(old) :]
        for r in conn.execute("select id from item where topic = ? and id like ?", (old, old + ".%"))
    }
    if taken := [n for n in ids.values() if conn.execute("select 1 from item where id = ?", (n,)).fetchone()]:
        sys.exit(f"{', '.join(taken)}: already on the board; an id is unique across the board")
    with conn:
        conn.execute("update topic set id = ?, title = iif(title = ?, ?, title) where id = ?", (new, old, new, old))
        for table in ("block", "item", *boardq.log_tables(conn)):
            conn.execute(f"update {table} set topic = ? where topic = ?", (new, old))
        for o, n in ids.items():
            conn.execute("update item set id = ? where topic = ? and id = ?", (n, new, o))
            for t in boardq.log_tables(conn):
                conn.execute(f"update {t} set item = ? where topic = ? and item = ?", (n, new, o))
            conn.execute("update item set fixes = ? where fixes = ?", (n, o))
        names = ids | {old: new}
        for topic, block, iid, ev in conn.execute(
            "select topic, block, id, evidence from item where evidence != ''"
        ).fetchall():
            moved = "/".join(names.get(s, s) for s in ev.split("/"))
            if moved != ev:
                conn.execute(
                    "update item set evidence = ? where topic = ? and block = ? and id = ?", (moved, topic, block, iid)
                )
        for it in boardq.items(conn):
            if it["topic"] == new:
                note = f"topic renamed from {old}" + (
                    f", id from {k}" if (k := next((o for o, n in ids.items() if n == it["id"]), None)) else ""
                )
                add_log(conn, it, it["status"], it["reason"], owner or session() or it["owner"], note)
        if os.path.isdir(old_dir):  # inside the transaction, so a failed move rolls the rows back
            os.rename(old_dir, new_dir)
            for o, n in ids.items():
                for d in glob.glob(os.path.join(glob.escape(new_dir), "**", o), recursive=True):
                    os.rename(d, os.path.join(os.path.dirname(d), n))
    print(f"{old} -> {new}: {len(ids)} item ids renamed")
    page(root, conn)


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
    checks = independent(it, args)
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
            note = "; ".join([args.note] * bool(args.note) + checks)
            set_status(root, conn, it, status, reason, args.owner or session(), note)
    print(it["path"])
    page(root, conn)


SIZES = ("", "S", "M", "L")


def independent(it, args):
    """The log's prover and reviewer lines; exits when an M or L item reaches done without two distinct names."""
    status, reason = checked(args.status, args.reason)
    size = max(it["size"] or "", args.size or "", key=SIZES.index)
    prover, reviewer = (args.prover or "").strip(), (args.reviewer or "").strip()
    if (prover or reviewer) and prover.casefold() == reviewer.casefold():
        sys.exit(f"{it['id']}: the second prover and the reviewer are separate agents (definition-of-done.md)")
    if status == "done" and not reason and size in ("M", "L") and not (prover and reviewer):
        sys.exit(
            f"{it['id']}: an item of size {size} reaches done only after a fresh second prover and a fresh reviewer, "
            "neither its builder (definition-of-done.md, A code change); name them with --prover and --reviewer"
        )
    return [f"{k}: {v}" for k, v in (("prover", prover), ("reviewer", reviewer)) if v]


def cmd_mv(root, conn, args):
    conn.execute("begin immediate")  # the read below and the write must see one state
    it = find(conn, args.id)
    checks = independent(it, args)
    with conn:
        set_status(
            root,
            conn,
            it,
            args.status,
            args.reason,
            args.owner or session(),
            "; ".join([args.note] * bool(args.note) + checks),
            args.pr,
            args.evidence,
            args.drop_pr,
        )
        if args.size:
            conn.execute(
                "update item set size = ? where topic = ? and block = ? and id = ?",
                (args.size, it["topic"], it["block"], it["id"]),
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
    if args.new == it["id"] and args.jira is not None:  # the same id: only the ticket is set
        with conn:
            conn.execute(
                "update item set jira = ? where topic = ? and block = ? and id = ?",
                (args.jira, it["topic"], it["block"], it["id"]),
            )
            add_log(
                conn, it, it["status"], it["reason"], args.owner or session() or it["owner"], f"jira set to {args.jira}"
            )
        print("/".join(x for x in (it["topic"], it["block_folder"], it["id"]) if x))
        page(root, conn)
        return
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
    proofs = [(o, folder(root, o)) for o in boardq.items(conn) if o["evidence"]]
    with conn:
        conn.execute(
            "update item set id = ?, jira = ? where topic = ? and block = ? and id = ?", (args.new, jira, *key)
        )
        for t in boardq.log_tables(conn):
            conn.execute(f"update {t} set item = ? where topic = ? and block = ? and item = ?", (args.new, *key))
        conn.execute("update item set fixes = ? where fixes = ?", (args.new, it["id"]))
        for o, base in proofs:
            path, hash_, frag = o["evidence"].partition("#")
            target, mine = os.path.normpath(os.path.join(base, path)), (o["topic"], o["block"], o["id"]) == key
            if target == old_dir or target.startswith(old_dir + os.sep):
                target = new_dir + target[len(old_dir) :]
            elif not mine:
                continue
            ev = os.path.relpath(target, new_dir if mine else base) + hash_ + frag
            where = (o["topic"], o["block"], args.new if mine else o["id"])
            conn.execute("update item set evidence = ? where topic = ? and block = ? and id = ?", (ev, *where))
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
    it["landed"] = sha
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
                if it["size"] in ("M", "L"):
                    print(
                        f"{ref}: every PR merged, landed {sha}; done needs mv {it['id']} done --prover … --reviewer …"
                    )
                elif has_evidence(folder(root, it), it):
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
    data["linked"] = boarddetail.build(root, conn, data["items"], folder)
    template = open(os.path.join(here, "..", "assets", "board.html"), encoding="utf-8").read()
    html = template.replace("__BOARD_DATA__", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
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
        if topic == "artifacts":
            bad.append(f"{topic}: {nested}")
            continue
        if topic not in topics:
            warns.append(f"warn {topic}: a folder with no topic row")
            inside(topic, os.path.join(art, topic))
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
    archive_log(root, conn, args)


def archive_log(root, conn, args):
    """Moves every log row of an item done --log-days ago or more into archive.db, then shrinks board.db."""
    where = "topic = ? and block = ? and item = ?"

    def due():
        keys = [
            (it["topic"], it["block"], it["id"])
            for it in boardq.items(conn, status_="done")
            if (age(it) if age(it) is not None else -1) >= args.log_days
        ]
        counts = [conn.execute(f"select count(*) from main.log where {where}", k).fetchone()[0] for k in keys]
        return sum(counts), [k for k, n in zip(keys, counts) if n]

    rows, keys = due()
    if args.dry_run:
        print(f"would archive {rows} log rows of {len(keys)} items")
        return
    if rows and "archive.log" not in boardq.log_tables(conn):
        boardq.attach(conn, boardq.archive_path(os.path.join(root, "board.db")))  # SQLite refuses it in a transaction
    conn.execute("begin immediate")
    rows, keys = due()
    with conn:
        for k in keys:
            conn.execute(
                "insert into archive.log (topic, block, item, at, status, reason, owner, note) select topic, block, "
                f"item, at, status, reason, owner, note from main.log where {where} order by rowid",
                k,
            )
            conn.execute(f"delete from main.log where {where}", k)
    print(f"archived {rows} log rows of {len(keys)} items")
    if conn.execute("pragma main.freelist_count").fetchone()[0]:
        try:
            conn.execute("vacuum main")
        except sqlite3.OperationalError as e:
            print(f"warn: board.db not shrunk, the next compact retries: {e}")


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


def project_docs(ws):
    """The markdown under each docs/ folder of a project under source/, past builds and dependencies."""
    found = []
    for top, dirs, _ in os.walk(os.path.join(ws, "source")):
        if os.path.basename(top) == "docs":
            found += glob.glob(os.path.join(top, "**", "*.md"), recursive=True)
            dirs[:] = []
        else:
            dirs[:] = [
                d for d in dirs if not d.startswith(".") and d not in ("node_modules", "target", "dist", "build")
            ]
    return found


def doc_text(root, extra=()):
    """The markdown under the workspace's docs/ and .claude/, its root notes, its projects' docs/ and the extra files, url-decoded."""
    ws = os.path.dirname(os.path.dirname(os.path.abspath(root)))
    sources = glob.glob(os.path.join(ws, "docs", "**", "*.md"), recursive=True)
    sources += glob.glob(os.path.join(ws, ".claude", "**", "*.md"), recursive=True) + glob.glob(
        os.path.join(ws, "*.md")
    )
    sources += project_docs(ws)
    return urllib.parse.unquote(
        "\n".join(
            pathlib.Path(p).read_text(encoding="utf-8", errors="ignore")
            for p in [*sources, *extra]
            if os.path.isfile(p)
        )
    )


def pins(root, its, text):
    """The paths no cleanup takes: each item's `evidence:` target and every artifacts path the text links."""
    art = os.path.join(root, "artifacts")
    pinned = [
        os.path.normpath(os.path.join(folder(root, it), it["evidence"].partition("#")[0]))
        for it in its
        if it["evidence"]
    ]
    pinned += [os.path.join(art, m.rstrip("/")) for m in re.findall(r"artifacts/([^\s)\]\"'`>#]+)", text)]
    return lambda p: any(p == x or p.startswith(x + os.sep) or x.startswith(p + os.sep) for x in pinned)


def footprint(p):
    if os.path.isdir(p) and not os.path.islink(p):
        return sum(os.lstat(os.path.join(dp, f)).st_size for dp, _, fs in os.walk(p) for f in fs)
    return os.lstat(p).st_size


def delete(p):
    shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.remove(p)


RUN_CAPTURES = {".argv", ".args", ".prompt", ".cwd", ".usage", ".calls", ".progress", ".kbdir", ".mode", ".path"}
BUILT = {".pyc", ".so", ".dylib", ".whl", ".o", ".zip", ".tar", ".tgz", ".7z"}
NAMED_ONLY = {".py", ".sh", ".mjs", ".cjs", ".js", ".ts", ".tsx", ".jsx", ".rs", ".c", ".h", ".css", ".map", ".md"}
GONE_DIRS = {"node_modules", "__pycache__", ".git", ".venv", "venv", "site-packages", "bin", *CACHES}


def waste(p, it, names, text):
    """True for a file a done item keeps no use for: a run capture, a build, an archive, OS litter, a landed patch,
    code or a note nothing names, or a binary."""
    f = os.path.basename(p)
    ext = os.path.splitext(f)[1].lower()
    if f == ".DS_Store" or ext in RUN_CAPTURES | BUILT:
        return True
    if ext in (".patch", ".diff"):
        return bool(it["landed"])
    if ext in NAMED_ONLY:
        return f not in (names if re.fullmatch(r"[\w.-]+", f) else text)
    if not os.path.isfile(p):
        return False
    try:
        with open(p, "rb") as fh:
            return fh.read(4) in BINARY_MAGIC
    except OSError:
        return False


def sweep(root, conn, it):
    """On done, deletes what the item folder holds beside evidence/ that is neither proof nor reusable."""
    d, art = folder(root, it), os.path.join(root, "artifacts")
    if not os.path.isdir(d):
        return
    its = boardq.items(conn)
    nested = [k for k in scopes(root, its) if k.startswith(d + os.sep)]
    ev = os.path.join(d, "evidence")
    proof = [os.path.join(dp, f) for dp, _, fs in os.walk(ev) for f in fs]
    proof = [p for p in proof if os.path.isfile(p) and os.path.getsize(p) < MB]
    text = doc_text(root, proof)
    names, kept = set(re.findall(r"[\w.-]+\.\w+", text)), pins(root, its, text)

    def gone(p):
        x = os.path.basename(p)
        return (x in GONE_DIRS or x.startswith("scratch-")) and not kept(p)

    notes = set()
    for dp, ds, fs in os.walk(d):
        ds[:] = [x for x in ds if not (p := os.path.join(dp, x)) == ev and not holds_scope(p, nested) and not gone(p)]
        notes |= {os.path.join(dp, f) for f in fs if os.path.splitext(f)[1].lower() in NAMED_ONLY}

    def named(f):
        return f in (names if re.fullmatch(r"[\w.-]+", f) else text)

    # a kept note keeps what it names in turn
    while add := {p for p in notes if named(os.path.basename(p)) and os.path.isfile(p) and os.path.getsize(p) < MB}:
        notes -= add
        more = "\n".join(pathlib.Path(p).read_text(encoding="utf-8", errors="ignore") for p in add)
        names |= set(re.findall(r"[\w.-]+\.\w+", more))
        text += "\n" + more
    take = []
    for dp, ds, fs in os.walk(d):
        for x in list(ds):
            p = os.path.join(dp, x)
            if p == ev or holds_scope(p, nested):
                ds.remove(x)
            elif gone(p):
                ds.remove(x)
                take.append(p)
        take += [
            os.path.join(dp, f)
            for f in fs
            if not os.path.islink(os.path.join(dp, f))
            and not kept(os.path.join(dp, f))
            and waste(os.path.join(dp, f), it, names, text)
        ]
    if not take:
        return
    moved, size = 0, 0
    for p in take:
        n = footprint(p)
        try:
            delete(p)
        except OSError as e:
            print(f"warn: kept {os.path.relpath(p, art)}: {e}")
            continue
        moved, size = moved + 1, size + n
        up = os.path.dirname(p)
        while up != d and not os.listdir(up):
            os.rmdir(up)
            up = os.path.dirname(up)
    print(f"swept: {moved} entries, {size // 1024} KB, deleted")


def cmd_prune(root, conn, args):
    """Deletes the screenshots, large binaries and scratch folders of work done --days ago, unless named or the only proof."""
    art, its = os.path.join(root, "artifacts"), boardq.items(conn)
    ws = os.path.dirname(os.path.dirname(os.path.abspath(root)))
    text = doc_text(root)
    linked = {m.rstrip("/") for m in re.findall(r"artifacts/([^\s)\]\"'`>#]+)", text)}
    names = set(re.findall(r"[\w.-]+\.(?:png|jpe?g|gif|webp)", text, re.I))
    kept = pins(root, its, text)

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

    size, verb = 0, "deleted" if args.yes else "would delete"
    for p in take:
        n = footprint(p)
        size += n
        if args.yes:
            delete(p)
        print(f"{verb} {os.path.relpath(p, art)} ({n // 1024} KB)")
    print(f"{verb}: {len(take)} entries, {size // MB} MB")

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
        for table in (*boardq.log_tables(conn), "item", "block", "topic"):
            conn.execute(f"delete from {table} where {'id' if table == 'topic' else 'topic'} = ?", (args.topic,))
    d = os.path.join(root, "artifacts", args.topic)
    print(f"{args.topic}: rows deleted" + (f"; its folder {d} is left for you to remove" if os.path.isdir(d) else ""))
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
    s = sub.add_parser("topic", help="print a topic's fields and its blocks; --jira sets its epic key")
    s.add_argument("topic")
    s.add_argument("--jira", help="the topic's epic key")
    s.add_argument("--rename", help="the new topic id: blocks, items, log, <topic>.<row> ids and the folder follow")
    s.add_argument("--owner")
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
    s.add_argument("--size", choices=("S", "M", "L"), help="the item's size, by work-size.md")
    s.add_argument("--prover", help="who re-ran the cases, never the builder; done above size S needs it")
    s.add_argument("--reviewer", help="who reviewed the change, never the builder; done above size S needs it")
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
    s.add_argument("--size", choices=("S", "M", "L"), help="the item's size, by work-size.md")
    s.add_argument(
        "--evidence",
        help="a path to the proof, relative to the item folder, when it lives outside the item's evidence/",
    )
    s.add_argument("--prover", help="who re-ran the cases, never the builder; done above size S needs it")
    s.add_argument("--reviewer", help="who reviewed the change, never the builder; done above size S needs it")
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
        "compact",
        help="zstd-compress files over 1 MB of work done --days ago; move the log of work done --log-days ago to archive.db",
    )
    s.add_argument("--days", type=int, default=60)
    s.add_argument("--log-days", type=int, default=30)
    s.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("prune", help="delete screenshots, large binaries and scratch folders of work done --days ago")
    s.add_argument("--days", type=int, default=7)
    s.add_argument("--yes", action="store_true", help="delete them; with no flag only list")
    s = sub.add_parser("rm", help="delete a topic's rows; its folder is left for you")
    s.add_argument("topic")
    args = p.parse_args()
    r = root(args)
    gone = os.path.join(r, "dropped-statuses")
    if os.path.exists(gone):
        boardq.drop(open(gone, encoding="utf-8").read().split("\n"))
    conn = db(r, write=args.cmd in ("add", "mv", "log", "rename", "land", "prs", "rm"))
    globals()["cmd_" + args.cmd](r, conn, args)
    for it in SWEEPS:
        try:
            sweep(r, conn, it)
        except OSError as e:
            print(f"warn: {it['id']} not swept: {e}")


if __name__ == "__main__":
    main()
