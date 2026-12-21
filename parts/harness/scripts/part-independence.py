"""List every line where a part names an external tool it does not own, or where a tool part and another part name each other.

Usage: part-independence.py <parts dir>...  Each dir's tools.toml maps a tool word to the parts that may name it.
Exit 1 with one line per hit, 0 when every part is independent.
"""

import re
import sys
import tomllib
from pathlib import Path

BASE = {"core", "python-uv"}
SKIP_DIRS = {"fixture", "node_modules", "engines", "__pycache__", ".git"}


def skills(part):
    return {Path(s["path"]).name for s in tomllib.loads((part / "part.toml").read_text()).get("skill", [])}


def load(dirs):
    owners, parts = {}, {}
    for d in map(Path, dirs):
        for word, who in tomllib.loads((d / "tools.toml").read_text()).get("owners", {}).items():
            owners.setdefault(word.lower(), set()).update([who] if isinstance(who, str) else who)
        for p in d.iterdir():
            if (p / "part.toml").is_file():
                parts[p.name] = p
    return owners, parts


def files(part):
    for f in sorted(part.rglob("*")):
        if f.is_file() and not SKIP_DIRS & set(f.relative_to(part).parts):
            try:
                yield f, f.read_text()
            except UnicodeDecodeError:
                continue


def hits(dirs):
    owners, parts = load(dirs)
    tool_parts = set().union(*owners.values())
    words = {w: re.compile(rf"(?<![\w-]){re.escape(w)}(?![\w-])", re.I) for w in owners}
    brought = [s for p in parts.values() for s in skills(p)]
    shared = {s for s in brought if brought.count(s) > 1}
    out = []
    for name, part in sorted(parts.items()):
        own_tool = name in tool_parts
        co_owners = set().union(*(who for who in owners.values() if name in who))
        others = {o for o in parts if o != name and (own_tool or o in tool_parts)} - (
            BASE | co_owners if own_tool else set()
        )
        own_skills = skills(part)
        part_res = {
            o: re.compile(
                "|".join([rf"`{re.escape(o)}`", rf"parts/{re.escape(o)}(?![\w-])"])
                + "".join(rf"|`{re.escape(s)}`" for s in skills(parts[o]) - own_skills - shared - {o})
            )
            for o in others
        }
        for n in tomllib.loads((part / "part.toml").read_text()).get("needs", []):
            if n in others:
                out.append(f"{name}\tpart.toml\tneeds {n}")
        for f, text in files(part):
            rel = f.relative_to(part)
            for i, line in enumerate(text.splitlines(), 1):
                found = [w for w, r in words.items() if name not in owners[w] and r.search(line)]
                found += [o for o, r in part_res.items() if r.search(line)]
                out += [f"{name}\t{rel}:{i}\t{w}\t{line.strip()[:140]}" for w in found]
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    lines = hits(sys.argv[1:])
    print("\n".join(lines) or "every part is independent")
    sys.exit(1 if lines else 0)
