#!/usr/bin/env -S uv run --script
"""List what one wired workspace's agent setup holds that another lacks, and the workspace names each item carries.

  scan.py [--for WS] [--root DIR] [--projects DIR]... [--repos-in DIR[,DIR]] [--name WS=NAME[,NAME]]...

A wired workspace is a folder under --root (default ~/workspace) whose CLAUDE.md holds the line @../agents/rules.md.
Its names are its folder name, the folders under each --repos-in folder of it (default source), and each --name given for it.
With --for, only the items WS lacks and its own not-wired and stale-link rows.
One tab-separated line per item: workspace, kind, item, path, names found (- for none), proposed home.
"""

import argparse, glob, json, os, re, sys

KINDS = (  # kind, folder in the workspace, home when the item names no workspace
    ("skill", ".claude/skills", "../agents/skills"),
    ("rule", ".claude/rules", "rules.md"),
    ("doc", ".claude/docs", "../agents/docs"),
)
SHARED = {"skill": "skills", "doc": "docs"}  # kind -> folder under ../agents
DRAFT = re.compile(r"draft($|[-.])")


def entries(folder):
    if not os.path.isdir(folder):
        return []
    return sorted(e for e in os.listdir(folder) if not e.startswith(".") and not DRAFT.match(e))


def text(path):
    paths = [path] if os.path.isfile(path) else []
    for d, ds, fs in os.walk(path) if not paths else ():
        ds[:] = [x for x in ds if not x.startswith(".") and not DRAFT.match(x)]
        paths += [os.path.join(d, f) for f in fs if not f.startswith(".") and not DRAFT.match(f)]
    out = []
    for p in paths:
        if os.path.isfile(p) and os.path.getsize(p) < 1_000_000:
            with open(p, encoding="utf-8", errors="ignore") as fh:
                out.append(fh.read())
    return "\n".join(out)


def delta(path, shared, body):
    """A workspace copy that reads the shared one as its base, or links parts of it, adds to it rather than shadowing it."""
    if os.path.isdir(path):
        return any(
            os.path.islink(os.path.join(path, e)) and "agents/" in os.readlink(os.path.join(path, e))
            for e in os.listdir(path)
        )
    return shared in body


def wired(root):
    for w in entries(root):
        try:
            with open(os.path.join(root, w, "CLAUDE.md"), encoding="utf-8") as fh:
                if "@../agents/rules.md" in fh.read().splitlines():
                    yield w
        except OSError:
            pass


def names_of(root, w, extra, repos_in):
    found = {w} | {n for n in extra.get(w, [])}
    for sub in repos_in:
        found |= {e for e in entries(os.path.join(root, w, sub))}
    return found


def items(root, projects, w):
    """{(kind, name): (path, text)} of the real items, plus links into ../agents as None."""
    base = os.path.join(root, w)
    out = {}
    for kind, folder, _ in KINDS:
        for e in entries(os.path.join(base, folder)):
            if kind == "rule" and not e.endswith(".md"):
                continue
            p = os.path.join(base, folder, e)
            name = e[:-3] if kind == "rule" else e
            if os.path.islink(p) and "agents/" in os.readlink(p):
                out[(kind, name)] = None if os.path.exists(p) else ("stale", p)
            else:
                out[(kind, name)] = (p, text(p))
    for d in projects:
        memory = os.path.join(d, re.sub(r"[/.]", "-", os.path.realpath(base)), "memory")
        for e in entries(memory):
            if e.endswith(".md") and e != "MEMORY.md":
                p = os.path.join(memory, e)
                out.setdefault(("memory", e[:-3]), (p, text(p)))
    try:
        with open(os.path.join(base, ".claude/settings.json"), encoding="utf-8") as fh:
            settings = json.load(fh)
        for k, v in settings.items() if isinstance(settings, dict) else ():
            out[("setting", k)] = (os.path.join(base, ".claude/settings.json"), json.dumps(v))
    except OSError, ValueError:
        pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--for", dest="to", help="the workspace that gains")
    ap.add_argument("--root", default=os.path.expanduser("~/workspace"))
    ap.add_argument("--projects", action="append", help="DIR, repeatable; default every account's ~/.claude*/projects")
    ap.add_argument(
        "--repos-in",
        default="source",
        help="DIR[,DIR], the folders of a workspace whose subfolders are its repos and tools",
    )
    ap.add_argument(
        "--name",
        action="append",
        default=[],
        help="WS=NAME[,NAME], the tracker keys, envs, channels and services of WS",
    )
    a = ap.parse_args()
    root = os.path.realpath(a.root)
    extra = {}
    for n in a.name:
        w, _, v = n.partition("=")
        extra.setdefault(w, []).extend(x for x in v.split(",") if x)
    ws = list(wired(root))
    names = sorted(
        set().union(*(names_of(root, w, extra, a.repos_in.split(",")) for w in ws)) if ws else set(), key=str.lower
    )
    pattern = {n: re.compile(r"(?<![\w-])%s(?!\w|-[^\W\d])" % re.escape(n), re.I) for n in names}
    if a.to and a.to not in ws:
        sys.exit(f"not a wired workspace: {a.to}")
    projects = a.projects or sorted(
        {
            os.path.realpath(p)
            for p in [
                *glob.glob(os.path.expanduser("~/.claude*/projects")),
                os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or "-", "projects"),
            ]
            if os.path.isdir(p)
        }
    )
    held = {w: items(root, projects, w) for w in ws}
    rules = os.path.join(root, "agents", "rules.md")
    # a doc rules.md names by its ../agents path is read there by design, so it needs no link
    at_path = ""
    if os.path.isfile(rules):
        with open(rules, encoding="utf-8") as fh:
            at_path = fh.read()
    homes = {k: h for k, _, h in KINDS} | {"memory": "rules.md or a skill", "setting": "wire.py"}
    print("workspace\tkind\titem\tpath\tnames\thome")
    for w in ws:
        for (kind, name), v in sorted(held[w].items()):
            if v is None:
                continue
            path = v[1] if v[0] == "stale" else v[0]
            path = (
                os.path.relpath(path, root)
                if path.startswith(root + os.sep)
                else path.replace(os.path.expanduser("~"), "~", 1)
            )
            if v[0] == "stale":
                if a.to in (None, w):
                    print(f"{w}\tstale link\t{name}\t{path}\t-\twire.py")
                continue
            base = os.path.basename(v[0])
            if kind in SHARED and os.path.lexists(os.path.join(root, "agents", SHARED[kind], base)):
                if a.to in (None, w) and not delta(v[0], f"agents/{SHARED[kind]}/{base}", v[1]):
                    print(f"{w}\tshadows shared\t{name}\t{path}\t-\twire.py")
                continue
            if (
                all((kind, name) in held[o] for o in ws if o != w)
                or a.to == w
                or (a.to and (kind, name) in held.get(a.to, {}))
            ):
                continue
            hits = [n for n in names if pattern[n].search(v[1])]
            print(f"{w}\t{kind}\t{name}\t{path}\t{','.join(hits) or '-'}\t{'stays' if hits else homes[kind]}")
        for kind, folder in SHARED.items():
            for e in entries(os.path.join(root, "agents", folder)):
                if (
                    (kind, e) not in held[w]
                    and a.to in (None, w)
                    and not (kind == "doc" and re.search(r"\.\./agents/docs/%s(?![\w./-])" % re.escape(e), at_path))
                ):
                    print(f"{w}\tnot wired\t{e}\tagents/{folder}/{e}\t-\twire.py")


if __name__ == "__main__":
    main()
