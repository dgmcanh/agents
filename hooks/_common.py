"""Helpers the hooks share: which files a Bash command touched, which lines it added, comment lines."""

import os, re, subprocess, time, tomllib

CODE = re.compile(r"\.(ts|tsx|js|jsx|mjs|cjs|py|go|java|rb|rs|c|h|cc|cpp|cs|php|sh|zsh|sql|tf)$")
# The languages whose line comments start with `#` or `--`; `//` and `/* */` hold everywhere.
HASH = re.compile(r"\.(py|rb|sh|zsh|tf|php)$")
DASH = re.compile(r"\.sql$")
RECENT_S = 180


def scope_root():
    """The folder holding every workspace, so a file outside it, a memory file say, is not gated."""
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    return os.path.dirname(os.path.abspath(project)) if project else None


def in_scope(path):
    root = scope_root()
    return root is None or os.path.abspath(path).startswith(root + os.sep)


def touched(command, cwd, project, pattern, skip):
    """Files matching pattern that the command names, resolved against cwd, project and `cd` targets, modified just now."""
    bases = [cwd, project]
    for m in re.finditer(r"\bcd\s+([\w./~-]+)", command):
        bases.append(os.path.join(cwd, os.path.expanduser(m.group(1))))
    seen, out = set(), []
    for tok in re.findall(r"[\w./~-]+", command):
        if not pattern.search(tok):
            continue
        for base in bases:
            p = os.path.abspath(os.path.join(base, os.path.expanduser(tok)))
            if p in seen or skip(p) or not os.path.isfile(p):
                continue
            if time.time() - os.path.getmtime(p) > RECENT_S:
                continue
            seen.add(p)
            out.append(p)
    return out


def added_lines(path):
    """Line numbers a git diff against HEAD adds, or None when the whole file is new to git."""
    path = os.path.abspath(path)
    d = os.path.dirname(path)
    try:
        top = subprocess.run(
            ["git", "-C", d, "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5
        )
        if top.returncode != 0:
            return None
        tracked = subprocess.run(
            ["git", "-C", d, "ls-files", "--error-unmatch", path], capture_output=True, text=True, timeout=5
        )
        if tracked.returncode != 0:
            return None
        diff = subprocess.run(
            ["git", "-C", d, "diff", "-U0", "HEAD", "--", path], capture_output=True, text=True, timeout=10
        )
    except Exception:
        return None
    lines = set()
    for m in re.finditer(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", diff.stdout, re.M):
        start, count = int(m.group(1)), int(m.group(2) or 1)
        lines.update(range(start, start + count))
    return lines


def line_markers(path=None):
    """The prefixes that start a line comment in path's language; every prefix when path is unknown."""
    if path is None:
        return ("//", "#", "--")
    return ("//",) + (("#",) if HASH.search(path) else ()) + (("--",) if DASH.search(path) else ())


def is_comment(line, in_block, path=None):
    """(is a comment line, still inside a block) for one stripped line of the file at path."""
    if in_block:
        return True, "*/" not in line
    if line.startswith("/*"):
        return True, "*/" not in line
    if line.startswith(line_markers(path)) and not line.startswith("#!"):
        return True, False
    return False, False


# a PEP 508 requirement: a name, optional extras and a version or marker after it, never a sentence
REQUIREMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*(\[[\w,\s-]*\])?\s*([<>=!~;@(].*)?")


def is_script_metadata(lines):
    """A PEP 723 `# /// script` block whose body is TOML: machine-read metadata, not prose."""
    if len(lines) < 2 or lines[0] != "# /// script" or lines[-1] != "# ///":
        return False
    if not all(re.fullmatch(r"#( .*)?", l) for l in lines[1:-1]):
        return False
    try:
        meta = tomllib.loads("\n".join(l[2:] for l in lines[1:-1]))
    except tomllib.TOMLDecodeError:
        return False
    deps = meta.get("dependencies", [])
    return (
        set(meta) <= {"requires-python", "dependencies"}
        and isinstance(meta.get("requires-python", ""), str)
        and re.fullmatch(r"[<>=!~ \d.,*]*", meta.get("requires-python", "")) is not None
        and isinstance(deps, list)
        and all(isinstance(d, str) and REQUIREMENT.fullmatch(d) for d in deps)
    )


def comment_text(text, path=None):
    """The text with every non-comment line blanked, so line numbers still match."""
    out, in_block = [], False
    for raw in text.splitlines():
        commented, in_block = is_comment(raw.strip(), in_block, path)
        out.append(raw if commented else "")
    return "\n".join(out)
