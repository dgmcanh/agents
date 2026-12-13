#!/usr/bin/env -S uv run --script
"""PreToolUse guard on Bash: refuses a CARGO_TARGET_DIR that names the target/ of another checkout (tauri-builds).

Cargo names a workspace member's build by its path inside the workspace, so checkouts that share a target/ swap test
binaries and build-script runs. The command's folder follows each `cd`, `pushd` and `popd` from the session's folder,
and a subshell's ends with it; an exported value is judged again at each later `cd`. Shell words, quotes, heredoc
bodies and comments are read by git-guard's parser. A value or a `cd` the shell expands is not judged. Fails open.
"""

import importlib.util, json, os, sys

NAME = "CARGO_TARGET_DIR="


def parser():
    path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "alteos-git", "hooks", "git-guard.py")
    spec = importlib.util.spec_from_file_location("git_guard", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def checkout(path):
    """The folder holding the `.git` that owns path, or None outside every checkout."""
    d = os.path.realpath(path)
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up


def setter(g, ws, k):
    """For an assignment word k, the word that makes it apply: "" at a command position, `export`, `env`, else None."""
    j = k - 1
    while j >= 0 and ws[j][2] is not None:
        w = ws[j][1]
        if g.ASSIGN.match(w) or w.startswith("-"):
            j -= 1
        elif j and ws[j - 1][1] in ("-u", "--unset"):
            j -= 2
        else:
            break
    if j < 0 or ws[j][2] is None:
        return "" if g.at_command(ws, k) else None
    return ws[j][1] if ws[j][1] in ("export", "env") and g.at_command(ws, j) else None


def folder(here, ws, k):
    """Where `cd` or `pushd` at word k goes from here; None when the shell decides it."""
    for _, w, e in ws[k + 1 :]:
        if e is None:
            break
        if w.startswith("-") and w != "-":
            continue
        return None if e or w == "-" or here is None else os.path.join(here, os.path.expanduser(w))
    return None if here is None else os.path.expanduser("~")


def pairs(command, cwd):
    """Each (value, folder) to judge: the value set and the folder the shell is in when it applies; None when unknown."""
    g = parser()
    ws = g.words(g.live(command))
    here, saved, exported, out = [cwd], [], [], []
    for k, (_, w, e) in enumerate(ws):
        if e is None:
            if w == "(":
                here.append(here[-1])
            elif w == ")" and len(here) > 1:
                here.pop()
            continue
        if w.startswith(NAME):
            how = setter(g, ws, k)
            if how is not None:
                value = None if e else w[len(NAME) :]
                out.append((value, here[-1]))
                if how == "export":
                    exported.append(value)
            continue
        if w not in ("cd", "pushd", "popd") or not g.at_command(ws, k):
            continue
        if w == "popd":
            here[-1] = saved.pop() if saved else None
        else:
            if w == "pushd":
                saved.append(here[-1])
            here[-1] = folder(here[-1], ws, k)
        out += [(value, here[-1]) for value in exported]
    return out


def main():
    data = json.load(sys.stdin)
    command = (data.get("tool_input") or {}).get("command") or ""
    for value, here in pairs(command, data.get("cwd") or os.getcwd()):
        if not value or here is None:
            continue
        target = os.path.join(here, os.path.expanduser(value))
        owner, mine = checkout(os.path.dirname(os.path.realpath(target))), checkout(here)
        if owner and mine and owner != mine:
            print(
                f"Refused: CARGO_TARGET_DIR names the target/ of {owner}, another checkout than {mine}. Cargo names a "
                "workspace member's build by its path inside the workspace, so the checkouts swap binaries and "
                f"build-script runs (tauri-builds skill). Seed this checkout's own: cp -c -R {owner}/target "
                f"{mine}/target, then build with no CARGO_TARGET_DIR. Nothing in this call ran, the steps chained "
                "before it included.",
                file=sys.stderr,
            )
            return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
