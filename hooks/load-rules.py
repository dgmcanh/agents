#!/usr/bin/env python3
"""SessionStart: prints chunk N (1-based) of rules.md, split between lines.

Claude Code saves a hook output over 10,000 characters to a file and shows a 2 KB preview, so one
`cat` of the rules loses most of them. Each SessionStart hook prints one chunk under the cap.
"""
import os, sys

CAP = 9000
HOOKS = 3


def chunks(text):
    out, cur = [], ""
    for line in text.splitlines(keepends=True):
        if cur and len(cur) + len(line) > CAP:
            out.append(cur)
            cur = ""
        cur += line
    return out + [cur] if cur else out


def main():
    n = int(sys.argv[1])
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rules.md")
    parts = chunks(open(path, encoding="utf-8").read())
    if n <= len(parts):
        print(parts[n - 1], end="")
    if n == HOOKS and len(parts) > HOOKS:
        print("\nrules.md outgrew the loader: Read `../agents/rules.md` from here on, and raise HOOKS in load-rules.py and wire.sh.")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("Read `../agents/rules.md` now: the SessionStart loader failed.")
