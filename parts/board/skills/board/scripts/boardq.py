"""The board store shared by board.py and the board page: the schema, the statuses with their reasons, and the queries."""

import os
import sqlite3

STATUSES = {
    "todo": ("", "specified"),
    "on hold": ("blocked", "parked", "waiting"),
    "in progress": ("",),
    "in review": ("", "testing"),
    "done": ("", "wont do", "duplicate", "spec", "known"),
}
OPEN = ["on hold", "in progress", "in review"]
KINDS = ("item", "defect")


def drop(names):
    """Removes statuses a board does not use; the lists are changed in place, so every importer sees it."""
    for n in names:
        STATUSES.pop(n, None)
        if n in OPEN:
            OPEN.remove(n)


ITEM_KEYS = (
    "id",
    "kind",
    "title",
    "status",
    "reason",
    "owner",
    "since",
    "size",
    "rows",
    "fixes",
    "landed",
    "evidence",
    "jira",
    "pr",
)
RESERVED = ("artifacts", "runs", "evidence", "work", "_status")
DDL = """
create table if not exists topic (id text primary key, title text default '', docs text default '', jira text default '');
create table if not exists block (topic text, id text, title text default '', docs text default '', jira text default '',
  folder text default '', primary key (topic, id));
create table if not exists item (topic text, block text default '', id text, kind text check (kind in ('item', 'defect')),
  title text default '', status text, reason text default '', owner text default '', since text default '',
  size text default '', rows text default '', fixes text default '', landed text default '', evidence text default '',
  jira text default '', pr text default '', primary key (topic, block, id));
create table if not exists log (topic text, block text, item text, at text, status text, reason text default '',
  owner text default '', note text default '');
create unique index if not exists item_id on item (id);
create index if not exists log_item on log (topic, block, item);
"""


def status(name):
    """The stored form of a status typed with a space, a hyphen or an underscore; None when it is not a status."""
    s = " ".join(name.replace("-", " ").replace("_", " ").split()).lower()
    return s if s in STATUSES else None


ARCHIVE_DDL = """
create table if not exists archive.log (id integer primary key, topic text, block text, item text, at text, status text,
  reason text default '', owner text default '', note text default '');
create index if not exists archive.log_item on log (topic, block, item);
"""


def connect(path, create=False):
    conn = sqlite3.connect(path, timeout=5)
    conn.row_factory = sqlite3.Row
    if create:
        conn.executescript(DDL)
    if path != ":memory:" and os.path.exists(archive_path(path)):
        attach(conn, archive_path(path))
    return conn


def archive_path(path):
    """archive.db beside board.db: the log rows `compact` moved out, git-ignored."""
    return os.path.join(os.path.dirname(path), "archive.db")


def attach(conn, path):
    conn.execute("attach ? as archive", (path,))
    conn.executescript(ARCHIVE_DDL)


def log_tables(conn):
    """The log tables an item's history spans: the archive's when it is attached, then board.db's."""
    attached = any(r[1] == "archive" for r in conn.execute("pragma database_list"))
    return ("archive.log", "main.log") if attached else ("main.log",)


def items(conn, topic=None, status_=None, kind=None):
    """Every item as a dict with its block folder and its folder path from the root, sorted by topic, block and id."""
    q = "select i.*, coalesce(b.folder, '') as block_folder from item i left join block b on b.topic = i.topic and b.id = i.block"
    where, args = [], []
    for col, val in (("i.topic", topic), ("i.status", status_), ("i.kind", kind)):
        if val:
            where.append(f"{col} = ?")
            args.append(val)
    q += (" where " + " and ".join(where) if where else "") + " order by i.topic, i.block, i.id"
    out = []
    for r in conn.execute(q, args):
        it = dict(r)
        it["path"] = "/".join(x for x in (it["topic"], it["block_folder"] or it["block"], it["id"]) if x)
        out.append(it)
    return out


def log(conn, it):
    """Archived rows come first: `compact` moves every row an item has, so a later row is always in board.db."""
    cols = "topic, block, item, at, status, reason, owner, note"
    where = "topic = ? and block = ? and item = ?"
    tables = log_tables(conn)
    q = " union all ".join(
        f"select {n} as part, rowid as n, {cols} from {t} where {where}" for n, t in enumerate(tables)
    )
    return [dict(r) for r in conn.execute(q + " order by part, n", (it["topic"], it["block"], it["id"]) * len(tables))]


def log_line(row):
    """`<at> <status>[/<reason>] (<owner>): <note>`, the shape `show` prints and the page shows."""
    if not row["status"]:  # a line migrated from a markdown board whose word was no status: kept whole in the note
        return " ".join(x for x in (row["at"], row["note"]) if x)
    s = row["status"] + (f"/{row['reason']}" if row["reason"] else "")
    return (
        f"{row['at']} {s}"
        + (f" ({row['owner']})" if row["owner"] else "")
        + (f": {row['note']}" if row["note"] else "")
    )


def dump(conn):
    """Every item with its log lines, for `json` and the page."""
    out = items(conn)
    for it in out:
        it["log"] = [log_line(r) for r in log(conn, it)]
    return out
