#!/usr/bin/env -S uv run --script
"""PreToolUse guard on Bash: refuses a pick of another run's files in a shared temp folder, by wildcard or by age.

`/tmp`, `$TMPDIR` and `/var/folders/…/T` hold every run's files: `rm` of a bare `tmp.*` there, or an `ls -t` pick of the
newest one, lands on another session's folder. Words, quotes and `sh -c` bodies are read by `_common.py`. Fails open.
"""

import json, os, re, sys

# the wildcard's folder is a shared temp folder, and its name part is empty or only mktemp's default `tmp.`
SHARED = re.compile(
    r"(\$\{?TMPDIR(:-/tmp/?)?\}?/?|(/private)?/tmp/|(/private)?/var/folders/[^/]+/[^/]+/T/)(?P<name>(tmp\.?)?)"
)
GLOB = re.compile(r"[*?\[]")
BY_AGE = re.compile(r"-[a-zA-Z]*t[a-zA-Z]*")


def anyones(word):
    """True when the word is a wildcard placed straight in a shared temp folder, with no name of the session's own."""
    path = word.strip("\"'")
    g = GLOB.search(path)
    return bool(g and SHARED.fullmatch(re.sub(r"/+", "/", path[: g.start()])))


def picked(command):
    """The words that pick another run's temp files, or None."""
    from _common import _substitutions, shell_commands, unheredoc

    text = unheredoc(command, lambda word, block: "")
    for words, _ in shell_commands(command):
        if words and os.path.basename(words[0]) == "rm" and any(anyones(w) for w in words[1:]):
            return " ".join(words)
    # shortcut: single quotes are opened so an `sh -c '…'` body is read; a quoted mention of a pick is refused too
    used = _substitutions(text.replace("'", " ").replace("<(", "$("))
    if "xargs" in text:
        used.append(text)
    for body in used:
        for words, _ in shell_commands(body):
            if words and os.path.basename(words[0]) == "ls" and any(BY_AGE.fullmatch(w) for w in words[1:]):
                if any(anyones(w) for w in words[1:]):
                    return " ".join(words)
    return None


def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    data = json.load(sys.stdin)
    words = picked((data.get("tool_input") or {}).get("command") or "")
    if words is None:
        return 0
    print(
        f"Refused: `{words}` picks by wildcard or age in a shared temp folder, where other runs' files sit. Bash calls "
        'share no variables, so keep mktemp and its cleanup in one call (d=$(mktemp -d) … rm -rf "$d"), or name the '
        "folder with a prefix of your own (mktemp -d /tmp/<task>.XXXX) and find it by that. Nothing in this call ran, "
        "the steps chained before it included.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
