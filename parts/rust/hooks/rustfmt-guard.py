#!/usr/bin/env -S uv run --script
"""PreToolUse guard on Bash: refuses `rustfmt <file>` that rewrites the file in place.

rustfmt given a file also rewrites every out-of-line module the file declares (its README, "Running rustfmt"), so in a
tree another session edits it restyles that session's files; run directly it also formats in the 2015 style unless
`--edition` names the crate's. Words, quotes and `sh -c` bodies are read by `_common.py`. Fails open.
"""

import json, os, re, sys

# a redirection, its target a separate word or joined to it: `< f.rs`, `>out.rs`, `2>&1`
REDIRECT = re.compile(r"^\d*(<<?<?|>>?)&?")
NO_WRITE = {"--check", "--version", "-V", "--help", "-h", "--print-config", "--emit=stdout"}
VALUED = {"--edition", "--style-edition", "--config-path", "--config", "--emit", "--color"}


def writes(args, listed=False):
    """Whether rustfmt with these arguments writes files in place; `listed` when xargs hands it the files."""
    args = next((args[:i] for i, a in enumerate(args) if a.startswith("#")), args)
    opts = args[: args.index("--")] if "--" in args else args
    if NO_WRITE & set(opts) or any(a == "--emit" and b == "stdout" for a, b in zip(opts, opts[1:])):
        return False
    files, skip, ended = [], False, False
    for a in args:
        m = REDIRECT.match(a)
        if skip or m:
            skip = bool(m) and m.end() == len(a)
        elif ended or not a.startswith(("-", "+")):
            files.append(a)
        elif a == "--":
            ended = True
        else:
            skip = a in VALUED
    return bool(files) or listed


def in_place(command):
    """The words of a rustfmt run that writes files in place, or None."""
    from _common import shell_commands

    for words, env in shell_commands(command):
        if words[:2] == ["rustup", "run"]:
            words = words[2:]
            while words and words[0].startswith("-"):
                words = words[1:]
            words = words[2:] if words[1:2] == ["--"] else words[1:]
        if words and os.path.basename(words[0]) == "rustfmt" and writes(words[1:], listed="<xargs>" in env):
            return " ".join(words)
    return None


def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "hook-kit", "hooks"))
    data = json.load(sys.stdin)
    words = in_place((data.get("tool_input") or {}).get("command") or "")
    if words is None:
        return 0
    print(
        f"Refused: `{words}` rewrites every module the file declares (`mod x;`) as well, and without the crate's own "
        "`--edition` it formats in the 2015 style. Format with `cargo fmt -p <crate>` once `cargo fmt -p <crate> -- "
        "--check` lists only files you changed; to format one file in a tree another session edits, pipe it: "
        "`rustfmt --edition <the crate's edition> < f.rs > <tmp> && mv <tmp> f.rs`. `--check` and `--emit stdout` "
        "pass. Nothing in this call ran, the steps chained before it included.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
