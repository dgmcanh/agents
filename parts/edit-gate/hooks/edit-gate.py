"""Handbook's edit gate: a PreToolUse hook that refuses a hand edit of what `handbook apply` wrote."""

import glob
import json
import os
import re
import shlex
import subprocess
import sys

sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "hook-kit", "hooks"))
from _common import unheredoc  # noqa: E402

TOOLS = {"Edit": "file_path", "MultiEdit": "file_path", "Write": "file_path", "NotebookEdit": "notebook_path"}
HOW = (
    "change it through Handbook: edit the file in its part's own folder or run `handbook add`, "
    "take a hand edit in with `handbook adopt`, switch parts with `handbook on` or `handbook off`, then run `handbook apply`"
)
# each wrapper with its options that take a value
WRAPPERS = {
    "sudo": {"-u", "-g", "-C", "-h", "-p", "-U", "-D"},
    "env": {"-u", "-C"},
    "nice": {"-n"},
    "xargs": {"-n", "-I", "-L", "-P", "-s", "-d", "-E"},
    "timeout": {"-s", "-k"},
    **dict.fromkeys(["command", "builtin", "nohup", "time", "exec", "export", "local", "declare", "readonly"], set()),
}
KEYWORDS = {"{", "}", "!", "if", "then", "elif", "else", "fi", "do", "done", "while", "until"}
SHELLS = {"sh", "bash", "zsh", "dash"}
ASSIGN = re.compile(r"[A-Za-z_]\w*=")
SUBST = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
GATE_PATH = re.compile(r"\.claude/parts/([^/\"\s\\]+)(/[^\"\s\\;']*)?")
GIT_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
OPS = re.compile(r"&?[<>]+[&|]?|[;&|()`]+")
VERSION = re.compile(r"""^version\s*=\s*["']([^"']+)["']""", re.M)
VALUED = {"-m", "-F", "-C", "-c", "-t", "--message", "--file", "--author", "--date", "--template", "--cleanup"}
VALUED |= {"--fixup", "--squash", "--reuse-message", "--reedit-message", "--trailer", "--pathspec-from-file"}
PART = re.compile(r"^(.*?parts/[^/]+)/")


def key(path):
    return path.casefold() if sys.platform == "darwin" else path


def scopes(cwd):
    """Each scope root with its state folder: the workspace above the session, every noted workspace, and the user."""
    home = os.path.expanduser("~")
    roots = []
    start = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    d = os.path.abspath(start)
    while True:
        if os.path.isfile(os.path.join(d, ".claude/handbook.toml")):
            roots.append(d)
            break
        if os.path.dirname(d) == d:
            break
        d = os.path.dirname(d)
    try:
        with open(os.path.join(home, ".handbook/state/workspaces")) as f:
            roots += [line.strip() for line in f if line.strip()]
    except OSError:
        pass
    out = {(r, os.path.join(r, ".claude/handbook")) for r in roots}
    out.add((home, os.path.join(home, ".handbook/state")))
    return out


def gates(root, target):
    """A gate's part folder and script as its source holds them, each as (path, under, (part, scope root))."""
    if not (isinstance(target, dict) and target.get("kind") == "member" and target.get("gate") is True):
        return []
    out = []
    for m in GATE_PATH.finditer(json.dumps(target.get("value"))):
        folder = os.path.join(root, ".claude/parts", m.group(1))
        for path in [folder, folder + (m.group(2) or "")]:
            out.append((os.path.realpath(path), False, (m.group(1), root)))
    return out


def guarded(cwd):
    """Every guarded path, as (path, under, part): `under` guards the folder below it too; the gates' sources; and
    the source folder of each part a scope links."""
    out, sources, live = [], [], []
    for root, state in scopes(cwd):
        try:
            with open(os.path.join(state, "lock.json")) as f:
                lock = json.load(f)
        except OSError:
            continue
        except ValueError:
            lock = {}
        out += [
            (os.path.join(state, "lock.json"), False, None),
            (os.path.join(state, "requests"), True, None),
            (os.path.join(root, ".claude/parts"), True, None),
            (os.path.join(root, ".claude/rules/handbook"), True, None),
        ]
        targets = lock.get("targets") if isinstance(lock, dict) else None
        for t in targets if isinstance(targets, list) else []:
            sources += gates(root, t)
            kind = t.get("kind") if isinstance(t, dict) else None
            path = (
                t.get({"link": "path", "copy": "path", "key": "file", "member": "file"}.get(kind, "")) if kind else None
            )
            if kind == "link" and isinstance(path, str) and path.startswith(".claude/parts/"):
                live.append((os.path.realpath(os.path.join(root, path)), True, path.rsplit("/", 1)[-1]))
            if isinstance(path, str):
                parts = t.get("parts") if isinstance(t.get("parts"), list) else []
                out.append((os.path.join(root, path), kind in ("link", "copy"), ", ".join(f"`{p}`" for p in parts)))
    return out, sources, live


def hit(path, whole, rules):
    """The guard that holds `path`, or None; `whole` also takes a folder above a guard, which rm and mv carry off."""
    k = key(path)
    for at, under, part in rules:
        a = key(at)
        if k == a or under and k.startswith(a + os.sep) or whole and a.startswith(k.rstrip(os.sep) + os.sep):
            return at, part
    return None


def operands(words):
    """The `-t` target folder, or None, and the words that are not flags."""
    dest, args, it = None, [], iter(words)
    for w in it:
        if w in ("-t", "--target-directory"):
            dest = next(it, None)
        elif w.startswith("--target-directory="):
            dest = w.split("=", 1)[1]
        elif not w.startswith("-"):
            args.append(w)
    return dest, args


def shell_writes(command, cwd, commits=None):
    """The paths a Bash command writes, as (path, whole), by a redirect, tee, rm, mv, sed -i, or cp and ln;
    each `git commit`, `git add` and commit-own.py run goes to `commits` as (kind, folder, its words or patch)."""
    commits = [] if commits is None else commits
    text = " ; ".join(unheredoc(command.replace("\\\n", " ")).split("\n"))
    lex = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>`")
    lex.whitespace_split = True
    parts = [text]
    try:
        tokens = list(lex)
    except ValueError:
        tokens, parts = [], text.split(" ; ")  # a line that does not lex, such as a stray quote, costs only itself
        for part in parts:
            line = shlex.shlex(part, posix=True, punctuation_chars=";&|()<>`")
            line.whitespace_split = True
            try:
                tokens += list(line) + [";"]
            except ValueError:
                tokens += part.split() + [";"]
    out, here, stack, dirs, env, words, next_is, tick = [], cwd, [], [], {}, [], None, False
    # shlex keeps a double-quoted `$( )` or backtick in one word, so read them from the text, minus single quotes
    bare = []
    for part in parts:
        single = double = False
        for c in part:
            if c == "'" and not double:
                single = not single
            elif c == '"' and not single:
                double = not double
            bare.append(" " if single or c == "'" else c)
        bare.append(" ; ")
    for m in SUBST.finditer("".join(bare)):
        out.extend(shell_writes(m.group(1) or m.group(2) or "", cwd, commits))

    def expand(word, cwd):
        word = re.sub(r"\$\{?([A-Za-z_]\w*)\}?", lambda m: env.get(m.group(1), m.group(0)), word)
        path = os.path.normpath(os.path.join(cwd, os.path.expanduser(os.path.expandvars(word))))
        return glob.glob(path) or [path] if any(c in path for c in "*?[") else [path]

    def statement(words):
        nonlocal here
        assigned, wrapper, wait = {}, None, False
        while words:
            head = words[0]
            if head in KEYWORDS or ASSIGN.match(head):
                if ASSIGN.match(head):
                    assigned.update([head.split("=", 1)])
            elif os.path.basename(head) in WRAPPERS:
                wrapper, wait = os.path.basename(head), os.path.basename(head) == "timeout"
            elif wrapper and head.startswith("-"):
                words = words[1:] if head in WRAPPERS[wrapper] else words
            elif wait:
                wait = False
            else:
                break
            words = words[1:]
        if not words or wrapper in ("export", "local", "declare", "readonly"):
            env.update(assigned)
        if not words:
            return
        cmd, (dest, args) = os.path.basename(words[0]), operands(words[1:])
        put = []
        own = next((i for i, w in enumerate(words) if w.endswith("commit-own.py")), None)
        runs = own is not None and (own == 0 or cmd == "uv" or "python" in cmd)
        flags, specs = split_args(words[own + 1 :]) if runs else ([], [])
        if len(specs) >= 2:
            commits.append(("own", expand(specs[0], here)[0], expand(specs[1], here)[0]))
        if cmd in ("cd", "pushd"):
            dirs.append(here)
            here = expand(args[0], here)[0] if args else os.path.expanduser("~")
        elif cmd == "popd" and dirs:
            here = dirs.pop()
        elif cmd in SHELLS:
            at = next(
                (i for i, w in enumerate(words) if w.startswith("-") and "c" in w and not w.startswith("--")), None
            )
            if at is not None and at + 1 < len(words):
                out.extend(shell_writes(words[at + 1], here, commits))
        elif (
            cmd in ("tee", "rm")
            or cmd == "sed"
            and any(
                w.startswith(("-i", "--in-place")) or (w.startswith("-") and not w.startswith("--") and "i" in w)
                for w in words[1:]
            )
        ):
            put = [(a, cmd == "rm") for a in args]
        elif cmd == "git":
            i, at = 1, here
            while i < len(words) and words[i].startswith("-"):
                if words[i] == "-C" and i + 1 < len(words):
                    at = expand(words[i + 1], here)[0]
                i += 2 if words[i] in GIT_VALUE else 1
            sub = words[i] if i < len(words) else None
            dest, args = operands(words[i + 1 :])
            if sub in ("commit", "add", "rm", "mv"):
                commits.append((sub, at, words[i + 1 :]))
            if sub == "rm":
                put = [(a, True) for a in args]
            elif sub == "mv" and args:
                put = [(s, True) for s in args[:-1]] + [(args[-1], False)]
            out.extend((p, whole) for a, whole in put for p in expand(a, at))
            put = []
        elif cmd in ("cp", "ln", "mv") and args:
            srcs = args if dest else args[:-1]
            dest = dest or args[-1]
            put = [(dest, False)] + [(os.path.join(dest, os.path.basename(s)), False) for s in srcs]
            put += [(s, True) for s in srcs] if cmd == "mv" else []
        out.extend((p, whole) for a, whole in put for p in expand(a, here))

    for tok in tokens + [";"]:
        punct = tok and set(tok) <= set(";&|()<>`")
        if next_is and not punct:
            if next_is == "target" or next_is == "maybe" and not (tok.isdigit() or tok == "-"):
                out.extend((p, False) for p in expand(tok, here))
            next_is = None
            continue
        next_is = None
        if not punct:
            words.append(tok)
            continue
        ops = OPS.findall(tok)
        for i, op in enumerate(ops):
            if "<" in op or ">" in op:
                # `<(` and `>(` open a process substitution, read as a subshell
                if ops[i + 1 : i + 2] == ["("]:
                    continue
                if words and words[-1].isdigit():
                    words.pop()
                # `>&` before a number duplicates a descriptor; `<` reads
                next_is = "skip" if ">" not in op else "maybe" if op.endswith("&") and op != "&>" else "target"
                continue
            for c in op:
                opening = c == "(" or c == "`" and not tick
                tick = not tick if c == "`" else tick
                if opening:
                    stack.append((here, words))
                    words = []
                    continue
                statement(words)
                words = []
                if c in ")`" and stack:
                    here, words = stack.pop()
    return out


def git_out(repo, *args):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def semver(text):
    m = VERSION.search(text or "")
    return tuple(int(n) for n in re.findall(r"\d+", m.group(1))) if m else None


def split_args(args):
    """The switches and the positional words of a command; an option that takes a value is in neither."""
    flags, specs, it = [], [], iter(args)
    for w in it:
        if w == "--":
            specs += list(it)
        elif w in VALUED:
            next(it, None)
        elif w.startswith("--"):
            flags.append(w)
        elif w.startswith("-") and len(w) > 1:
            for k, c in enumerate(w[1:], 2):
                if c in "mFCct":
                    # `-am msg` takes the next word, `-mfeat` holds its value
                    if k == len(w):
                        next(it, None)
                    break
                flags.append("-" + c)
        else:
            specs.append(w)
    return flags, specs


def changed(at, specs, untracked=False):
    """The files under `specs`, run from `at`, that differ from HEAD, as paths from the repo's top."""
    names = (git_out(at, "diff", "--name-only", "HEAD", "--", *specs) or "").split("\n")
    if untracked:
        names += (git_out(at, "ls-files", "-o", "--exclude-standard", "--full-name", "--", *specs) or "").split("\n")
    return {n for n in names if n}


def patch_files(path):
    """The files a commit-own patch changes, from both sides of each header, and the hunk of each."""
    try:
        with open(path, errors="replace") as f:
            text = f.read()
    except OSError:
        return {}
    hunks = {}
    for chunk in re.split(r"^diff --git ", text, flags=re.M)[1:]:
        m = re.match(r"a/(\S+) b/(\S+)", chunk)
        if m:
            hunks.update(dict.fromkeys(m.groups(), chunk))
    return hunks


def unraised(top, files, new):
    """Each part `files` reach whose part.toml, read by `new`, is not above HEAD's version."""
    out = []
    for d in sorted({m.group(1) for f in files if (m := PART.match(f))}):
        toml = f"{d}/part.toml"
        old = semver(git_out(top, "show", f"HEAD:{toml}"))
        if old is None:
            continue
        text = new(toml) if toml in files else ""
        if text is None:
            continue
        now = semver(text)
        if now is None or now <= old:
            out.append((os.path.basename(d), toml, ".".join(map(str, old))))
    return out


def main():
    data = json.load(sys.stdin)
    cwd = data.get("cwd") or os.getcwd()
    tool, inp, commits = data.get("tool_name"), data.get("tool_input") or {}, []
    if tool in TOOLS:
        path = inp.get(TOOLS[tool])
        paths = [(os.path.normpath(os.path.join(cwd, os.path.expanduser(path))), False)] if path else []
    elif tool == "Bash":
        paths = shell_writes(inp.get("command") or "", cwd, commits)
    else:
        return 0
    rules, sources, live = guarded(cwd)
    for path, whole in paths:
        found = hit(path, whole, rules)
        source = whole and hit(os.path.realpath(path), True, sources)
        applied = whole and hit(os.path.realpath(path), True, live)
        if found:
            at, part = found
            owner = f", written for part {part}" if part else ""
            reason = f"{path} is Handbook's output ({at}{owner}); {HOW}."
        elif source:
            at, (part, root) = source
            lead = f"{path} is" if key(os.path.realpath(path)) == key(at) else f"{path} holds {at},"
            reason = (
                f"{lead} the gate of part `{part}`, which {root} still runs; with it gone every Bash call "
                f"there is refused. Run `handbook off {part}` and `handbook apply` in each scope that has it on, and "
                "let the person approve the gate's removal, before you move or delete it."
            )
        elif applied:
            reason = (
                f"{path} is in part `{applied[1]}`, which a scope runs straight from this checkout, so whatever "
                "imports or links it breaks at once. Copy it to its new place, point everything that uses it there, "
                "run `handbook apply`, and leave the old file's delete to the person (the harness-change skill, "
                "step 4); a file nothing will use again is the person's to delete too."
            )
        if found or source or applied:
            return deny(reason)
    added = set()
    for kind, at, data in commits:
        top = (git_out(at, "rev-parse", "--show-toplevel") or "").strip()
        if not top:
            continue

        def disk(path, top=top):
            try:
                with open(os.path.join(top, path)) as f:
                    return f.read()
            except OSError, ValueError:
                return None

        def index(path, top=top):
            return disk(path) if (top, path) in added else git_out(top, "show", f":{path}")

        if kind == "own":
            hunks = patch_files(data)
            files = set(hunks)

            def new(path, hunks=hunks):
                if "+++ /dev/null" in hunks[path]:
                    return None
                m = re.search(r"""^\+(version\s*=\s*["'][^"']+["'])""", hunks[path], re.M)
                return m.group(1) if m else ""
        else:
            flags, specs = split_args(data)
            every = set(flags) & ({"-a", "--all"} if kind == "commit" else {"-A", "--all", "-u", "--update"})
            if kind == "add":
                if specs or every:
                    added |= {(top, p) for p in changed(at, specs, not set(flags) & {"-u", "--update"})}
                continue
            if kind in ("rm", "mv"):
                here = os.path.realpath(at)
                moved = [os.path.join(specs[-1], os.path.basename(s)) for s in specs[:-1]] if kind == "mv" else []
                added |= {(top, os.path.relpath(os.path.join(here, p), top)) for p in specs + moved}
                continue
            staged = set((git_out(top, "diff", "--cached", "--name-only") or "").split()) | {
                p for t, p in added if t == top
            }
            if specs:
                files = changed(at, specs)
                own = set(files)
                files |= staged if "-i" in flags or "--include" in flags else set()

                def new(path, own=own, index=index, disk=disk):
                    return disk(path) if path in own else index(path)
            elif every:
                files, new = changed(at, []), disk
            else:
                files, new = staged, index
        stale = unraised(top, files, new)
        if stale:
            names = "; ".join(f"`{name}` ({toml}, at {old} in HEAD)" for name, toml, old in stale)
            return deny(
                f"This commit changes {names} without raising its `version` in the same commit. Raise it in "
                "part.toml by the handbook skill's MAJOR, MINOR or PATCH rule and commit that file with the change, "
                "since Handbook names a part's change to every scope that has it on by its version."
            )
    return 0


def deny(reason):
    hook = {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}
    print(json.dumps({"hookSpecificOutput": hook}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
