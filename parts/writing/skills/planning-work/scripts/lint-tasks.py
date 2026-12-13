"""Print each acceptance-checklist section that names a screen but carries no `Task:` line; exit 1 on any.

Usage: uv run lint-tasks.py FILE...   |   uv run lint-tasks.py --self-test
"""

import re
import sys
import tempfile
from pathlib import Path

UI = r"screens?|views?|modals?|dialogs?|drawers?|popovers?|buttons?|toasts?|menus?|checkbox(es)?|portal route"
# a bare "page" in a line is as often API paging, so it counts only in a heading or when the page shows something
SCREEN = re.compile(rf"\b({UI}|pages? (shows?|lists?|opens?|displays?))\b", re.I)
HEADING = re.compile(rf"\b({UI}|pages?)\b", re.I)
ITEM = re.compile(r"^\s*- ")


def lint(path):
    hits, title, start, screen, task = [], None, 0, False, False

    def close():
        if title and screen and not task:
            hits.append(f"{path}:{start}: section '{title}' names a screen and has no `Task:` line")

    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        if line.startswith("## "):
            close()
            title, start, task = line[3:].strip(), n, False
            screen = bool(HEADING.search(title))
        elif ITEM.match(line):
            screen = screen or bool(SCREEN.search(line))
            task = task or "Task:" in line
    close()
    return hits


def self_test():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d, "c.md")
        f.write_text(
            "## A. The table\n- [ ] A1. Answers one page of rows.\n"
            "## B. The page\n- [ ] B1. The dialog shows the count.\n"
            "## C. The page\n- [ ] C0. Task: from the alert, an engineer replays a group and sees it leave the list.\n"
            "- [ ] C1. The drawer shows the error.\n"
            "## D. Review\n- [ ] D1. The portal route `/review` lists the claims, and a modal confirms each.\n"
            "## E. The API\n- [ ] E1. Answers the page after the cursor as a tab-separated file.\n"
        )
        hits = lint(f)
        assert len(hits) == 2 and "'B. The page'" in hits[0] and "'D. Review'" in hits[1], hits
    print("ok   a screen section with no task line is named; a task line or no screen passes")


def main(args):
    if args == ["--self-test"]:
        return self_test()
    if not args:
        sys.exit("usage: lint-tasks.py FILE... | --self-test")
    hits = [h for a in args for h in lint(a)]
    print("\n".join(hits)) if hits else None
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
