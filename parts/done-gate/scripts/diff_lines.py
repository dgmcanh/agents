"""The base and the changed lines a self-review tool reads: shared by diff-mutants.py and diff-callers.py."""

import re
import subprocess

CODE = re.compile(r"\.(py|ts|tsx|js|jsx|mjs|cjs|rs)$")
TEST = re.compile(r"(?:^|/)(?:tests?|__tests__)/|[.-](?:spec|test)\.[cm]?[jt]sx?$|(?:^|/)test_[\w-]+\.py$|_test\.py$")
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@ ?(.*)$")


def git(*args, check=True):
    return subprocess.run(
        ["git", "-c", "core.quotePath=false", *args], capture_output=True, text=True, errors="replace", check=check
    ).stdout


def base(ref=None):
    """The given ref, else the merge base with origin/main or origin/master, else HEAD."""
    if ref:
        return ref
    for main in ("origin/main", "origin/master"):
        found = git("merge-base", "HEAD", main, check=False).strip()
        if found:
            return found
    return "HEAD"


def hunks(ref, config=()):
    """(path, old start, old count, new start, new count, header, removed lines) per hunk of the working tree against ref.

    config is extra `-c key=value` pairs for git diff."""
    cfg = [x for kv in config for x in ("-c", kv)]
    prefixes = ("--src-prefix=a/", "--dst-prefix=b/")  # a diff.noprefix config would drop them
    out = git(*cfg, "diff", "-U0", "--no-color", "--no-ext-diff", *prefixes, ref, "--", ".")
    path, found, current = None, [], None
    for line in out.splitlines():
        if line.startswith("diff --git "):
            path, current = None, None
        elif current is None and line.startswith("--- "):
            path = None if line == "--- /dev/null" else line[6:].removesuffix("\t")
        elif current is None and line.startswith("+++ "):
            path = path if line == "+++ /dev/null" else line[6:].removesuffix("\t")
        elif (m := HUNK.match(line)) and path:
            a, b, c, d = (int(x) if x is not None else 1 for x in m.groups()[:4])
            current = [path, a, b, c, d, m.group(5), []]
            found.append(current)
        elif line.startswith("-") and current:
            current[6].append(line[1:])
    return found


def changed_lines(ref):
    """{path: [new line numbers]} of the added lines in non-test code files."""
    lines = {}
    for path, _, _, start, count, _, _ in hunks(ref):
        if CODE.search(path) and not TEST.search(path) and count:
            lines.setdefault(path, []).extend(range(start, start + count))
    for path in git("ls-files", "--others", "--exclude-standard").splitlines():  # git diff skips new untracked files
        if CODE.search(path) and not TEST.search(path):
            with open(path, errors="replace") as f:
                lines[path] = list(range(1, sum(1 for _ in f) + 1))
    return lines
