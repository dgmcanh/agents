# /// script
# requires-python = ">=3.14"
# ///
"""A seeded random walk over a running page through agent-browser, checking properties at every state it reaches.

uv run walk.py <url> <out dir> [--steps 40] [--seed 1] [--session S] [--roundtrip]

The properties: no uncaught page error, no console error, no new `broken` line from look(), an interactive control
left on every state, and with --roundtrip a reload on a changed URL showing the same headings. Each failure is shrunk
to the fewest actions that still show it, replayed from a fresh load, and written to <out dir>/walk.json.
"""

import argparse
import json
import random
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

LOOK = (Path(__file__).parent / "look.js").read_text()
INIT = Path(__file__).parent / "walk-init.js"
CLICK = {"button", "link", "tab", "checkbox", "radio", "switch", "menuitem", "menuitemcheckbox", "option", "combobox"}
CLICK |= {"slider", "treeitem"}
FILL = {"textbox", "searchbox", "spinbutton"}
# a page is read once it has loaded and its DOM has not changed for 300ms, as a loader or a fetch settles
QUIET = "document.readyState === 'complete' && performance.now() - (window.__walkQuiet ?? 0) > 300"
VALUES = ["", "a", "0", "-1", "99999999999", "Nguyễn Thị Phương Thảo", "Rechtsschutzversicherungsgesellschaften" * 2]


class Browser:
    def __init__(self, session: str):
        self.session = session

    def run(self, *args: str) -> str:
        r = subprocess.run(["agent-browser", "--session", self.session, *args], capture_output=True, text=True)
        return r.stdout.strip()

    def data(self, *args: str) -> dict:
        try:
            return json.loads(self.run(*args, "--json")).get("data") or {}
        except json.JSONDecodeError:
            return {}

    def targets(self) -> list[dict]:
        refs = self.data("snapshot", "-i").get("refs", {})
        seen: dict[tuple, int] = {}
        out = []
        for ref in sorted(refs, key=lambda r: int(r[1:])):
            role, name = refs[ref].get("role"), refs[ref].get("name", "")
            if role in CLICK or role in FILL:
                nth = seen[(role, name)] = seen.get((role, name), -1) + 1
                out.append({"ref": ref, "role": role, "name": name, "nth": nth})
        return out

    def look(self) -> list[dict]:
        self.run("eval", LOOK)
        raw = self.run("eval", "JSON.stringify(look())")
        try:
            v = json.loads(raw)
            return (json.loads(v) if isinstance(v, str) else v)["findings"]
        except json.JSONDecodeError, TypeError, KeyError:
            return []

    def headings(self) -> list[str]:
        refs = self.data("snapshot").get("refs", {})
        return sorted(r.get("name", "") for r in refs.values() if r.get("role") == "heading")

    def settle(self) -> None:
        # a click that navigates can leave the wait reading the old page, so it repeats until the document holds still
        held = None
        for _ in range(10):
            self.run("wait", "--load", "load")
            self.run("wait", "--fn", QUIET)
            now = self.run("eval", "performance.timeOrigin")
            if now == held:
                return
            held = now

    def fresh(self, url: str) -> None:
        # a new browser each time: a page saves its state as it unloads, so no clear from inside it holds
        self.run("close")
        self.run("--init-script", str(INIT), "open", url)
        self.settle()

    def recorded(self) -> list[list[str]]:
        raw = self.run("eval", "JSON.stringify(window.__walkTake ? window.__walkTake() : [])")
        try:
            v = json.loads(raw)
            return json.loads(v) if isinstance(v, str) else v
        except json.JSONDecodeError, TypeError:
            return []


def act(b: Browser, a: dict) -> bool:
    """Perform one recorded action; False when its target is gone, so a replay diverged."""
    if a["verb"] in ("back", "forward", "reload"):
        b.run(a["verb"])
        b.settle()
        return True
    if a["verb"] == "escape":
        b.run("press", "Escape")
        b.settle()
        return True
    key = (a["role"], a["name"], a["nth"])
    hit = next((t for t in b.targets() if (t["role"], t["name"], t["nth"]) == key), None)
    if not hit:
        return False
    if a["verb"] == "fill":
        b.run("fill", f"@{hit['ref']}", a["value"])
    else:
        b.run("click", f"@{hit['ref']}")
    b.settle()
    return True


def check(b: Browser, base: set, roundtrip_from: str | None, url: str) -> list[dict]:
    out = [{"property": p, "key": k, "say": k} for p, k in b.recorded()]
    for f in b.look():
        if f.get("severity") == "broken" and (f["kind"], f.get("where")) not in base:
            out.append({"property": "look-broken", "key": f"{f['kind']} {f.get('where')}", "say": f.get("say", "")})
    if not b.targets():
        out.append({"property": "dead-end", "key": url, "say": f"no interactive control left at {url}"})
    if roundtrip_from is not None:
        before = b.headings()
        b.run("reload")
        b.settle()
        if b.headings() != before:
            out.append({"property": "url-roundtrip", "key": url, "say": f"a reload of {url} shows other headings"})
        out += [{"property": p, "key": k, "say": k} for p, k in b.recorded()]
    return out


def replay(b: Browser, url: str, path: list[dict], base: set, want: tuple) -> bool:
    """True when the actions, replayed from a fresh load, show the same failure at some step."""
    b.fresh(url)
    if any((f["property"], f["key"]) == want for f in check(b, base, None, url)):
        return True
    for a in path:
        if not act(b, a):
            return False
        # the walk checked only after a step that ended back on its origin, and those carry the url
        if "url" in a and any((f["property"], f["key"]) == want for f in check(b, base, a.get("roundtrip"), a["url"])):
            return True
    return False


def shrink(b: Browser, url: str, path: list[dict], base: set, want: tuple) -> list[dict]:
    # the shortest failing tail first, since a failure most often needs only its last few actions
    n = 1
    while n < len(path):
        if replay(b, url, path[-n:], base, want):
            path = path[-n:]
            break
        n *= 2
    # then passes until one drops nothing: a step that a later dropped step needed can go on the next pass
    dropped = True
    while dropped:
        dropped, i = False, 0
        while i < len(path):
            trial = path[:i] + path[i + 1 :]
            if replay(b, url, trial, base, want):
                path, dropped = trial, True
            else:
                i += 1
    return path


def walk(url: str, out: Path, steps: int, seed: int, session: str, roundtrip: bool) -> dict:
    rng, b = random.Random(seed), Browser(session)
    try:
        return walk_in(b, rng, url, out, steps, seed, roundtrip)
    finally:
        b.run("close")


def walk_in(b: Browser, rng: random.Random, url: str, out: Path, steps: int, seed: int, roundtrip: bool) -> dict:
    origin = urlsplit(url)[:2]
    b.fresh(url)
    base = {(f["kind"], f.get("where")) for f in b.look() if f.get("severity") == "broken"}
    path: list[dict] = []
    failures = {(f["property"], f["key"]): f | {"step": -1, "path": []} for f in check(b, base, None, url)}
    last = b.run("get", "url")
    for n in range(steps):
        ts = b.targets()
        if not ts or rng.random() < 0.1:
            a = {"verb": rng.choice(["back", "reload", "escape"])}
        else:
            t = rng.choice(ts)
            a = {
                "verb": "fill" if t["role"] in FILL else "click",
                "role": t["role"],
                "name": t["name"],
                "nth": t["nth"],
            }
            if a["verb"] == "fill":
                a["value"] = rng.choice(VALUES)
        act(b, a)
        now = b.run("get", "url")
        if urlsplit(now)[:2] != origin:
            undo = "forward" if a["verb"] == "back" else "back"
            b.run(undo)
            b.settle()
            path += [a, {"verb": undo}]
            now = b.run("get", "url")
        else:
            path.append(a)
        step = path[-1]
        step["url"] = now
        if roundtrip and now != last:
            step["roundtrip"] = last
        last = now
        for f in check(b, base, step.get("roundtrip"), now):
            failures.setdefault((f["property"], f["key"]), f | {"step": n, "path": list(path)})
    out.mkdir(parents=True, exist_ok=True)
    for i, (want, f) in enumerate(failures.items()):
        f["shrunk"] = shrink(b, url, f["path"], base, want)
        replay(b, url, f["shrunk"], base, want)
        shot = out / f"fail-{i}-{f['property']}.png"
        b.run("screenshot", str(shot))
        f["shot"] = str(shot)
    result = {"url": url, "seed": seed, "steps": steps, "failures": list(failures.values())}
    (out / "walk.json").write_text(json.dumps(result, indent=1, ensure_ascii=False))
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("out", type=Path)
    ap.add_argument("--steps", type=int, default=40)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--session", default="walk")
    ap.add_argument("--roundtrip", action="store_true")
    a = ap.parse_args()
    r = walk(a.url, a.out, a.steps, a.seed, a.session, a.roundtrip)
    for f in r["failures"]:
        steps = " > ".join(x["verb"] + (f" {x['role']} '{x['name']}'" if "role" in x else "") for x in f["shrunk"])
        print(f"{f['property']}: {f['key']} | {len(f['shrunk'])} steps: {steps}")
    print(f"count: {len(r['failures'])}, seed {a.seed}, {a.steps} steps")
    sys.exit(1 if r["failures"] else 0)


if __name__ == "__main__":
    main()
