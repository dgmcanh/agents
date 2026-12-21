#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""List every other line in the repo that names what the diff defines, changes or removes.

usage: diff-callers.py [--base REF] [--max N]

The names are the definitions on added or removed lines and the function around each hunk. Each is searched with
`git grep -w` over tracked and untracked files; the diff's own added lines are left out. Read every caller it
lists before you hand the change over.
"""

import argparse, os, pathlib, re, sys, tempfile

from diff_lines import CODE, TEST, base, git, hunks

PY_DEFS = re.compile(r"^\s*(?:async\s+)?(?:def|class)\s+(\w+)|^([A-Za-z_]\w*)\s*(?::[^=]+)?=(?!=)", re.M)
JS_DEFS = re.compile(
    r"^(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function\s*\*?|class|interface|type|enum|const|let|var)\s+(\w+)"
    r"|^\s+(?:(?:public|private|protected|static|async|readonly)\s+)*(\w+)\s*\([^)]*\)\s*(?::[^{]+)?\{\s*$",
    re.M,
)
RS_DEFS = re.compile(
    r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:(?:const|async|unsafe)\s+)*(?:fn|struct|enum|trait|type|const|static|mod)\s+(\w+)",
    re.M,
)
SKIP = set(
    "if for while switch catch return function constructor main init __init__ self this super test it describe".split()
)
DRIVERS = "*.py diff=python\n*.go diff=golang\n*.rs diff=rust\n*.java diff=java\n*.cs diff=csharp\n" + "".join(
    f"*.{x} diff=jsts\n" for x in ("ts", "tsx", "js", "jsx", "mjs", "cjs")
)
JS_FUNCNAME = "\n".join(  # the first pattern that matches wins, a ! one rejects; git shows group 1 as the header
    (
        r"![ \t]*(if|for|while|switch|catch|else|return|do|try)[ \t({]",
        r"^([ \t]*(export[ \t]+)?(default[ \t]+)?(async[ \t]+)?(function|class|interface|enum)[ \t].*)",
        r"^([ \t]*(export[ \t]+)?(const|let)[ \t]+[A-Za-z_$][A-Za-z0-9_$]*[ \t]*=.*(=>|function).*)",
        r"^([ \t]+((public|private|protected|static|async|readonly|get|set)[ \t]+)*[A-Za-z_$][A-Za-z0-9_$]*[ \t]*(<.*>)?\(.*\{[ \t]*)$",
    )
)


def names(text, path):
    found = {".py": PY_DEFS, ".rs": RS_DEFS}.get(pathlib.Path(path).suffix, JS_DEFS).finditer(text)
    return {n for m in found for n in m.groups() if n and len(n) > 2 and n not in SKIP}


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument("--base")
    p.add_argument("--max", type=int, default=15)
    a = p.parse_args(argv)
    os.chdir(git("rev-parse", "--show-toplevel").strip())
    with tempfile.NamedTemporaryFile("w", suffix=".gitattributes") as attrs:
        attrs.write(DRIVERS)
        attrs.flush()
        found = hunks(base(a.base), (f"core.attributesFile={attrs.name}", f"diff.jsts.xfuncname={JS_FUNCNAME}"))

    where, own = {}, set()
    for path, _, _, start, count, header, removed in found:
        if not CODE.search(path) or TEST.search(path):
            continue
        added = (
            pathlib.Path(path).read_text(errors="replace").split("\n")[start - 1 : start - 1 + count] if count else []
        )
        own.update(f"{path}:{n}" for n in range(start, start + count))
        for kind, text in (("changed", header), ("changed", "\n".join(added)), ("removed", "\n".join(removed))):
            for n in names(text, path):
                where.setdefault(n, set()).add(f"{kind} in {path}")
    if not where:
        print("no defined or changed name in the diff")
        return 0
    for name in sorted(where):
        out = git("grep", "--untracked", "-n", "-I", "-w", "-F", "-e", name, check=False).splitlines()
        refs = [r for r in out if ":".join(r.split(":", 2)[:2]) not in own]
        print(f"{name} ({', '.join(sorted(where[name]))}): {len(refs)} references")
        for r in refs[: a.max]:
            print(f"  {r[:200]}")
        if len(refs) > a.max:
            print(f"  … {len(refs) - a.max} more: git grep -n -w -F {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
