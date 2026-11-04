"""The board page: renders the kanban of board.html from the embedded board.db, through PyScript on Pyodide.
`view` inlines this file after boardq.py; the page's markers hold the database and the meta data."""

import base64
import datetime
import json

from pyscript import document, window
from pyscript.ffi import create_proxy

import boardq

STALE = 7
COPY_ICON = (
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 8V4H8"/><rect x="4" y="8" width="16" height="12" rx="2"/>'
    '<path d="M2 14h2M20 14h2M15 13v2M9 13v2"/></svg>'
)


def by_id(i):
    return document.getElementById(i)


def el(tag, cls="", text=None, html=None, **attrs):
    n = document.createElement(tag)
    if cls:
        n.className = cls
    if text is not None:
        n.textContent = text
    if html is not None:
        n.innerHTML = html
    for k, v in attrs.items():
        n.setAttribute(k.replace("_", "-"), v)
    return n


def put(parent, *kids):
    for k in kids:
        if k is not None:
            parent.append(k)
    return parent


def on(node, event, fn):
    node.addEventListener(event, create_proxy(lambda e: fn(e)))
    return node


def link(text, href):
    return el("a", text=text, href=href, target="_blank", rel="noopener")


def slug(s):
    return s.replace(" ", "-")


def age(since):
    """Whole days since the last status change, as board.py ls counts them; None with no date."""
    try:
        return (datetime.date.today() - datetime.date.fromisoformat((since or "")[:10])).days
    except ValueError:
        return None


def load():
    raw = base64.b64decode(by_id("board-db").textContent.strip())
    with open("/board.db", "wb") as f:
        f.write(raw)
    conn = boardq.connect("/board.db")
    return boardq.dump(conn), json.loads(by_id("board-meta").textContent)


ITEMS, META = load()
OPEN = boardq.OPEN
ACTIVE = [i for i in ITEMS if i["status"] != "done"]


def is_stale(it):
    d = age(it["since"])
    return it["status"] in OPEN and (STALE if d is None else d) >= STALE


def prs(it):
    return (it["pr"] or "").split()


def prompt(it):
    """The text pasted into an agent session to work on the item."""
    lines = [
        f"Work on {it['jira'] + ', ' if it['jira'] else ''}board item {it['id']}: {it['title']}",
        f"Load the board skill, read the item with `board.py show {it['id']}`, move it to in progress and carry it to done.",
        f"It is a defect of {it['fixes']}." if it["fixes"] else "",
        f"Plan row: {it['rows']}" if it["rows"] else "",
        *[f"Pull request: {u}" for u in prs(it)],
        f"Last log line: {it['log'][-1]}" if it["log"] else "",
    ]
    return "\n".join(x for x in lines if x)


def topic_prompt(topic):
    items = [i for i in ACTIVE if i["topic"] == topic]
    return "\n".join(
        [
            f"Work on every item of board topic {topic} that is not done.",
            f"Load the board skill, list them with `board.py ls {topic}`, start with the ones already in flight, and carry each one to done.",
            *[f"- {i['id']} ({i['status']}{', ' + i['jira'] if i['jira'] else ''}): {i['title']}" for i in items],
        ]
    )


toast_timer = None


def toast(text):
    global toast_timer
    by_id("toast").textContent = text
    if toast_timer is not None:
        window.clearTimeout(toast_timer)
    toast_timer = window.setTimeout(create_proxy(lambda: setattr(by_id("toast"), "textContent", "")), 2000)


def write(text, done):
    window.navigator.clipboard.writeText(text).then(
        create_proxy(lambda _: toast(done)),
        create_proxy(lambda _: toast("Copy failed: the browser blocked the clipboard")),
    )


def copy(it):
    write(prompt(it), f"Prompt for {it['id']} copied")


changed, open_count = {}, {}
for i in ITEMS:
    if (i["since"] or "") > changed.get(i["topic"], ""):
        changed[i["topic"]] = i["since"]
for i in ACTIVE:
    open_count[i["topic"]] = open_count.get(i["topic"], 0) + 1
# topics with open items first, each group by its latest status change
TOPICS = sorted({i["topic"] for i in ITEMS})
TOPICS.sort(key=lambda t: changed.get(t, ""), reverse=True)
TOPICS.sort(key=lambda t: not open_count.get(t))

sel = by_id("topic")
sel.options.item(0).textContent += f" ({len(ACTIVE)})"
for t in TOPICS:
    put(sel, el("option", text=f"{t} ({open_count.get(t, 0)})", value=t))
by_id("topic-prompt").innerHTML = COPY_ICON
on(
    by_id("topic-prompt"),
    "click",
    lambda e: write(topic_prompt(state["topic"]), f"Prompt for topic {state['topic']} copied"),
)

state = {"q": "", "topic": "", "defects": False, "closed": False}
try:
    state.update(json.loads(window.localStorage.getItem("board-filters") or "{}"))
except Exception:
    pass
params = window.URLSearchParams.new(window.location.search)
if params.size:
    state.update(
        q=params.get("q") or "",
        topic=params.get("topic") or "",
        defects=params.get("defects") == "1",
        closed=params.get("closed") == "1",
    )
if state["topic"] not in TOPICS:
    state["topic"] = ""
by_id("q").value = state["q"]
sel.value = state["topic"]
by_id("defects").checked = state["defects"]
by_id("closed").checked = state["closed"]


def matches(it):
    if state["topic"] and it["topic"] != state["topic"]:
        return False
    if state["defects"] and it["kind"] != "defect":
        return False
    text = " ".join(
        str(it[k]) for k in ("id", "kind", "title", "topic", "block", "owner", "jira", "pr", "reason")
    ).lower()
    return all(w in text for w in state["q"].lower().split())


def card(it):
    days = age(it["since"])
    stale = is_stale(it)
    copy_button = el(
        "button",
        "copy",
        html=COPY_ICON,
        type="button",
        title="Copy a prompt to work on this item",
        aria_label=f"Copy prompt for {it['id']}",
    )
    on(copy_button, "click", lambda e: copy(it))
    age_title = (
        "No date in since"
        if days is None
        else f"{days} days in {it['status']}" + (f", {STALE} days or more" if stale else "")
    )
    top = put(
        el("span", "top"),
        el("span", "id", text=it["id"]),
        el("span", "badge defect", text="defect") if it["kind"] == "defect" else None,
        el("span", "badge", text=it["size"], title="Size") if it["size"] else None,
        el("span", "badge reason-tag", text=it["reason"], title="Reason") if it["reason"] else None,
        el("span", "age" + (" stale" if stale else ""), text="?" if days is None else f"{days}d", title=age_title),
        copy_button,
    )
    opener = put(el("button", "open", type="button"), el("span", "title", text=it["title"]))
    on(opener, "click", lambda e: show(it))
    note = it["log"][-1].split(": ", 1)[1] if it["status"] == "on hold" and it["log"] and ": " in it["log"][-1] else ""
    where = " / ".join(x for x in (it["topic"], it["block"]) if x) + (f"  ·  {it['owner'][:12]}" if it["owner"] else "")
    return put(
        el("div", "card"),
        top,
        opener,
        el("span", "reason", text=note) if note else None,
        el("span", "where", text=where),
    )


def render(e=None):
    try:
        window.localStorage.setItem("board-filters", json.dumps(state))
    except Exception:
        pass
    tp = by_id("topic-prompt")
    n = len([i for i in ACTIVE if i["topic"] == state["topic"]])
    tp.disabled = not state["topic"] or not n
    tp.title = (
        "Pick a topic to copy a prompt for it"
        if not state["topic"]
        else f"Copy a prompt to work on the {n} open items of {state['topic']}"
        if n
        else f"{state['topic']} has no open item"
    )
    tp.setAttribute("aria-label", tp.title)
    shown = [i for i in ITEMS if matches(i)]
    statuses = [s for s in boardq.STATUSES if state["closed"] or s != "done"]
    board = by_id("board")
    board.replaceChildren()
    for s in statuses:
        items = sorted((i for i in shown if i["status"] == s), key=lambda i: i["since"] or "", reverse=True)
        cards = put(el("div", "cards"), *([card(i) for i in items] or [el("p", "empty muted", text="Nothing here")]))
        col = put(
            el("section", "column", aria_label=s),
            put(el("div", "column-head"), el("h2", text=s), el("span", "count muted", text=str(len(items)))),
            cards,
        )
        col.style.setProperty("--hue", f"var(--s-{slug(s)})")
        board.append(col)
    visible = [i for i in shown if i["status"] in statuses]
    open_ = [i for i in visible if i["status"] in OPEN]
    by_id(
        "summary"
    ).textContent = f"{len(visible)} items, {len(open_)} in flight, {len([i for i in open_ if is_stale(i)])} at {STALE} days or more"


def show(it):
    d = by_id("detail")
    folder = f".workspace/board/{it['path']}/"
    vscode = "vscode://file" + window.encodeURI(f"{META['root']}/{it['path']}")
    copy_button = el("button", html=COPY_ICON + "Copy prompt", type="button")
    on(copy_button, "click", lambda e: copy(it))
    links = put(
        el("div", "links"),
        copy_button,
        link("Open in VS Code", vscode),
        link("Item folder", folder),
        link("Plan row", it["rows"]) if it["rows"] else None,
        link(it["jira"], META["jira"] + it["jira"]) if it["jira"] and META["jira"] else None,
        *[link("PR #" + u.rsplit("/", 1)[-1], u) for u in prs(it)],
    )
    close = el("button", "close", text="×", type="button", aria_label="Close")
    on(close, "click", lambda e: d.close())
    head = put(el("div", "detail-head"), el("h2", text=f"{it['id']}  {it['title']}", id="detail-title"), close)
    status = el("span", "badge status", text=it["status"] + (f" / {it['reason']}" if it["reason"] else ""))
    status.style.setProperty("--hue", f"var(--s-{slug(it['status'])})")
    fields = el("dl", "fields")
    for k, v in (
        ("Status", status),
        ("Since", it["since"]),
        ("Topic", it["topic"]),
        ("Block", it["block"]),
        ("Kind", it["kind"]),
        ("Size", it["size"]),
        ("Owner", it["owner"]),
        ("Fixes", it["fixes"]),
        ("Landed", it["landed"]),
        ("Evidence", it["evidence"]),
    ):
        if v:
            put(fields, el("dt", text=k), put(el("dd"), v) if not isinstance(v, str) else el("dd", text=v))
    log = put(el("ol"), *[el("li", text=line) for line in reversed(it["log"])])
    d.replaceChildren(put(el("div", "detail"), head, fields, links, put(el("div", "log"), el("h3", text="Log"), log)))
    d.showModal()


def closer(e):
    if e.target == e.currentTarget:  # JsProxy identity: `is` compares the proxies, not the nodes
        e.currentTarget.close()


on(by_id("detail"), "click", closer)


def bind(i, key, prop):
    def handler(e):
        state[key] = getattr(e.target, prop)
        render()

    on(by_id(i), "input" if prop == "value" and i == "q" else "change", handler)


bind("q", "q", "value")
bind("topic", "topic", "value")
bind("defects", "defects", "checked")
bind("closed", "closed", "checked")
render()
