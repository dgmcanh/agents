"""List every line where a part names a part or a tool its kind does not let it name.

Usage: part-independence.py <parts dir>...  Each dir's tools.toml lists its tool parts with their aliases; every
other part is a workflow. A workflow names only the parts it needs; a tool part names only the library tool parts
it needs, a library bringing nothing the model reads. `[roles]` lists each role a part provides, with the words that
name it; a part that says them needs the role or provides it. Exit 1 with one line per hit, 0 when every part keeps its kind.
"""

import re
import sys
import tomllib
from pathlib import Path

SKIP_DIRS = {"node_modules", "__pycache__", ".git"}
MODEL_READ = {"rule", "skill", "slash_command", "agent", "docs"}
DECLARES = re.compile(r"^\s*(name|needs|provides|tools)\s*=")


def manifest(part):
    return tomllib.loads((part / "part.toml").read_text())


def load(dirs):
    tools, roles, parts, problems = {}, {}, {}, []
    for d in map(Path, dirs):
        toml = d / "tools.toml"
        lists = tomllib.loads(toml.read_text() if toml.is_file() else "")
        roles |= lists.get("roles", {})
        for part, aliases in lists.get("tools", {}).items():
            for a in aliases:
                for other, theirs in tools.items():
                    if a.lower() in map(str.lower, theirs):
                        problems.append(f"{part}\ttools.toml\talias {a} also names {other}")
            tools[part] = aliases
        for p in d.iterdir():
            if (p / "part.toml").is_file():
                parts[p.name] = p
    return tools, roles, parts, problems


def names(word, line):
    """True when the line holds the word as a token: a hyphen, a dot or a CamelCase step ends it, `_` and a letter do not.
    A CamelCase step is a lower-case letter then a capital, so a word inside a base64 run like `VLghIW` stays glued."""
    for m in re.finditer(re.escape(word), line, re.I):
        a, b = line[m.start() - 1 : m.start()], line[m.end() : m.end() + 1]
        glued_before = a == "_" or (a.isalnum() and not (a.islower() and m.group()[0].isupper()))
        glued_after = b == "_" or (b.isalnum() and not (m.group()[-1].islower() and b.isupper()))
        if not glued_before and not glued_after:
            return True
    return False


def files(part):
    for f in sorted(part.rglob("*")):
        if f.is_file() and not SKIP_DIRS & set(f.relative_to(part).parts):
            try:
                yield f, f.read_text()
            except UnicodeDecodeError:
                continue


def cycle(start, needs):
    """The first needs path from `start` back to itself, or None."""
    stack, seen = [(start, [start])], set()
    while stack:
        at, path = stack.pop()
        for n in needs.get(at, []):
            if n == start:
                return path + [n]
            if n not in seen:
                seen.add(n)
                stack.append((n, path + [n]))
    return None


# a dict key alone at the start of its line, as in a multi-line dict, is data
LEAD_KEY = re.compile(r"""^\s*(["'])[\w-]+\1\s*:""")


def quoted(o):
    """A part's name as a whole quoted string, except where it is data: a subscript key or a dict key."""
    q = lambda n: rf"([\"']){re.escape(o)}\{n}"  # noqa: E731
    sub, key = r"(?<=[\w\])]\[)", r"(?:(?<=[{,])|(?<=[{,]\s))"
    return "|".join([rf"(?<![\w\])]\[)(?<![{{,])(?<![{{,]\s){q(1)}", rf"{sub}{q(2)}(?!\])", rf"{key}{q(3)}(?!\s*:)"])


def hits(dirs):
    tools, roles, parts, out = load(dirs)
    m = {name: manifest(p) for name, p in parts.items()}
    needs = {name: mf.get("needs", []) for name, mf in m.items()}
    provides = {name: set(mf.get("provides", [])) for name, mf in m.items()}
    provided = set().union(*provides.values())
    library = {
        t for t in tools if t in m and not MODEL_READ & set(m[t]) and "outputStyle" not in m[t].get("settings", {})
    }
    brought = [Path(s["path"]).name for mf in m.values() for s in mf.get("skill", [])]
    shared = {s for s in brought if brought.count(s) > 1}
    found = []
    for name, part in parts.items():
        own_skills = {Path(s["path"]).name for s in m[name].get("skill", [])}
        mention = {
            o: re.compile(
                "|".join([rf"`{re.escape(o)}`", quoted(o), rf"parts/{re.escape(o)}(?![\w-])"])
                + "".join(
                    rf"|`{re.escape(s)}`"
                    for s in {Path(x["path"]).name for x in m[o].get("skill", [])} - own_skills - shared - {o}
                )
            )
            for o in parts
            if o != name
        }
        words = {a: t for t, aliases in (tools | roles).items() if t != name for a in aliases}
        beyond = [n for n in needs[name] if name in tools and n not in library and n.removeprefix("?") not in roles]
        allowed = {n.removeprefix("?") for n in needs[name] if n not in beyond} | provides[name]
        used = provides[name] | {n.removeprefix("?") for n in needs[name] if n[:1] == "?" or n in provided}
        found += [(name, "part.toml", 0, f"unlisted role {r}") for r in used - set(roles)]
        found += [(name, "part.toml", 0, f"needs {n}") for n in beyond]
        path = cycle(name, needs)
        if path and name == min(path[:-1]):
            found.append((name, "part.toml", 0, "needs cycle " + " -> ".join(path)))
        for f, text in files(part):
            rel = str(f.relative_to(part))
            for i, line in enumerate(text.splitlines(), 1):
                if rel == "part.toml" and DECLARES.match(line):
                    continue
                keyless = LEAD_KEY.sub("", line)
                named = {o for o, r in mention.items() if r.search(keyless)}
                named |= {t for a, t in words.items() if names(a, line)}
                found += [(name, f"{rel}:{i}", i, o, line.strip()[:140]) for o in sorted(named - allowed - {name})]
    for h in sorted(found, key=lambda h: (h[0], h[1].split(":")[0], h[2], h[3])):
        out.append("\t".join([h[0], h[1], h[3], *h[4:]]))
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    lines = hits(sys.argv[1:])
    print("\n".join(lines) or "every part keeps its kind")
    sys.exit(1 if lines else 0)
