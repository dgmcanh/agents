#!/usr/bin/env -S uv run --script
"""Shell gate: a Bash write of a code file or of source text (style, markup, docs, config) under a source tree is refused;
the other paths a Bash call writes go to `qboard gate --path`, the board's check an Edit or a Write meets as well."""

import json, os, re, subprocess, sys
from functools import cache
from glob import glob
from itertools import dropwhile, islice, takewhile
from pathlib import Path

sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "hook-kit", "hooks"))
import _common as kit  # noqa: E402

ASSIGN_WORD = re.compile(r"^[A-Za-z_]\w*=")
WRAPPERS = {
    "sudo",
    "doas",
    "env",
    "nice",
    "nohup",
    "time",
    "timeout",
    "command",
    "exec",
    "xargs",
    "stdbuf",
    "setsid",
    "ionice",
}
WRAPPER_VALUED = {
    "-u",
    "-g",
    "-n",
    "-s",
    "-k",
    "-C",
    "-D",
    "-p",
    "-r",
    "-t",
    "-h",
    "-U",
    "-I",
    "-L",
    "-P",
    "-d",
    "-a",
} | {"--user", "--group", "--signal", "--kill-after", "--unset", "--chdir", "--adjustment", "--class", "--classdata"}
FLAG_ONLY = (
    {("time", "-p"), ("command", "-p")}
    | {("sudo", f) for f in ("-n", "-s", "-k", "-P")}
    | {("doas", "-n"), ("doas", "-s")}
    | {("xargs", f) for f in ("-r", "-t", "-p")}
)
KEYWORDS = {"if", "while", "until", "then", "do", "else", "elif", "{", "!"}
SHELLS = {"sh", "bash", "zsh", "dash"}
PYTHON = re.compile(r"python[\d.]*")
UV_VALUED = {"--with", "--python", "-p", "--project", "--directory", "--env-file", "--group", "--extra"}
UV_VALUED |= {"-w", "--with-requirements", "--with-editable", "--package", "--only-group", "--no-group", "--no-extra"}
UV_VALUED |= {"--index", "--default-index", "-i", "--index-url", "--extra-index-url", "-f", "--find-links"}
UV_VALUED |= {"--cache-dir", "--config-file", "--exclude-newer", "--python-platform", "-C", "--config-setting"}
DURATION = re.compile(r"\d+(?:\.\d+)?[smhd]?")
# per interpreter: the script letters, the letters whose value may be the next word, those that take only a glued value, one option
INPLACE = {"perl": ("eE", "I", "MmxdDCF", r"0(?:x[\da-fA-F]*|[0-7]*)|l[0-7]*|."), "ruby": ("e", "IrCEX", "FxWTK", ".")}
# ruby's long options whose value may be the next word
LONG_VALUED = {"--encoding", "--external-encoding", "--internal-encoding", "--enable", "--disable", "--dump"}
PATCH_VALUED = {"-i": "-i", "--input": "-i", "-d": "-d", "--directory": "-d", "-o": "-o", "--output": "-o"}
PATCH_VALUED |= {k: k for k in ("-p", "--strip", "-r", "--reject-file", "-D", "-B", "-F", "-V", "-z", "-Y", "-g", "-x")}
PATCH_VALUED |= {k: k for k in ("--get", "--debug", "--fuzz", "--suffix", "--prefix", "--basename-prefix", "--ifdef")}
PATCH_VALUED |= {k: k for k in ("--version-control", "--reject-format", "--quoting-style")}
GIT_APPLY_VALUED = {"-p", "-C", "--directory", "--whitespace", "--exclude", "--include", "--build-fake-ancestor"}
SOURCE_ROOT = re.compile(r"/(?:source|\.workspace/\.wt|bench)/|/workspace/(?:agents|[^/]+/parts)/")
BUILT = {"node_modules", "dist", "build", "coverage"}
GENERATED = re.compile(rf"/(?:{'|'.join(BUILT)}|\.next)/")
# the text a source tree keeps beside its code, which Edit and Write make as well
TEXT = re.compile(r"\.(css|scss|less|html|vue|svelte|md|mdx|json|jsonc|toml|ya?ml|svg|xml|ini|cfg)$")
PWD = re.compile(r"\$\{PWD\}|\$PWD\b|\$\(pwd\)|`pwd`")
SUBST = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
# an unset variable: a path holding it stays unknown, never the hook's own environment
UNKNOWN = "$__SHELL_GATE_UNKNOWN__"
# `$PWD` held unresolved through `written`, so a shell string it returns resolves it after its own `cd`
HELD_PWD = "$__SHELL_GATE_PWD__"
# the staged key of the folders a `mkdir` earlier in the command makes; no path can equal it
MADE = "\0mkdir"
BRACE = re.compile(r"\{([^{}]*,[^{}]*)\}")
EXEC = {"-exec", "-execdir", "-ok", "-okdir"}
EDITORS = INPLACE | dict.fromkeys(("sed", "gsed"), ("ef", "", "", "."))
GREPS = {"grep", "egrep", "fgrep", "ggrep", "rg"}
GREP_VALUED = re.compile(
    r"-\w*[efmABCgtTdjM]|--(?:include|exclude|exclude-dir|i?glob|type|type-not|regexp|file|sortr?|colou?r|max-\w+"
    r"|(?:after-|before-)?context|threads|encoding|engine|replace|type-add)"
)
FIND_NAME = re.compile(r"-i?(?:name|path)")
# what opens or shuts a quote or a substitution, and a `$(…)` body: quoted text whole, one level of parentheses inside it
OPENS = re.compile(r"\\.|\$'(?:[^'\\]|\\.)*'|[\"'`]|[$<]\(", re.S)
QUOTED = r"'[^']*'|\"(?:[^\"\\]|\\.)*\""
BODY = re.compile(rf"((?:[^()\"'\\]|\\.|{QUOTED}|\((?:[^()\"']|{QUOTED})*\)){{0,4000}}+)\)", re.S)
ENV = re.compile(r"\$(?:\{(\w+)\}|(\w+))")
# where an edit takes what it is fed: `{}`, a variable, or a listing put in place, each path after a NUL
SLOT = re.compile(r"\{\}|\$\{?(\w+)\}?|(?:\0[^\0]+)+")
# a function's head up to the bracket that opens its body
FUNCTION = re.compile(r"(?:\bfunction\s+([\w.:-]+)\s*(?:\(\s*\))?|(?<![\w.:$-])([\w.:-]+)\s*\(\s*\))\s*[{(]")
# the staged keys of what the command defines: its functions by name, every body, the known names, and the characters read by name
FUNCTIONS, DEFINED, NAMES, SPENT = "\0functions", "\0defined", "\0names", "\0spent"
DECLARES = {"export", "local", "readonly", "declare", "typeset"}
LOOPS = {"while", "until"}
# a script's functions call each other deeper than substitutions nest, so a call counts for a tenth of one
CALL = 0.1
NAME = re.compile(r"\$(?:(\d|[@*]|[A-Za-z_]\w*)|\{(\w+|[@*])(?::?(?:-([^}]*)|\?[^}]*))?\})")
NAME_OR_QUOTED = re.compile(rf"\\.|{QUOTED}|{NAME.pattern}", re.S)


def deny(reason):
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
        )
    )


def shell_paths(data):
    """The code and source text paths a Bash call writes, resolved against its cwd."""
    out = set()
    # a shell fed the command drops each NUL, gets U+FFFD for half a surrogate pair, and runs the rest
    command = (data.get("tool_input", {}).get("command") or "").replace("\0", "")
    command = kit.expand_vars(PWD.sub("${PWD}", re.sub(r"[\ud800-\udfff]", "\ufffd", command)))
    walk(kit, command, data.get("cwd") or os.getcwd(), out)
    return sorted(p for p in out if not kit.SCRATCH.search(os.path.realpath(p)))


def walk(kit, command, here, out, depth=0, bodies=None, staged=None, piped=None):
    """Adds the code paths a command writes to out, following each `cd` from folder here, and returns the folder it ends in.
    A substitution walked inside it shares bodies, since its text holds the tags of heredocs held by the outer walk."""
    bodies = [] if bodies is None else bodies
    staged = {} if staged is None else staged

    def hold(word, block):
        """Holds a heredoc's body aside and leaves a tag after its `<<WORD`, keeping the rest of the opener line in the walk."""
        bodies.append(block)
        # shell_paths drops every NUL from the command, so no command can type a tag
        return f"{word}\0{len(bodies) - 1}\0"

    text, safe = uncommented(re.sub(r"\\\n", " ", kit.unheredoc(command, hold)))
    try:
        out |= fed_files(kit, command, here)
    except RecursionError:
        # a listing nested too deep costs the command's listings their check, never the direct writes
        pass
    # a backtick body is walked whole as a substitution, so its operators do not split this line
    safe = re.sub(r"`[^`]*`", lambda m: re.sub(r"[;&|()\n]", "_", m.group(0)), safe)
    stack, start, orelse, prev, opened = [], 0, False, "", []
    defined, every, names = functions(safe), staged.setdefault(DEFINED, []), staged.setdefault(NAMES, {})
    outer = dict(names)
    for i, c in enumerate(safe + ";"):
        if i < start:
            continue
        if i in defined and KEYWORDS.issuperset(text[start:i].split()):
            # a definition runs nothing: its body is read at each call, or below when no call is seen
            name, at, end = defined[i]
            every.append({"text": text, "span": slice(at, end), "here": here, "read": False})
            staged.setdefault(FUNCTIONS, {})[name] = every[-1]
            start = end + 1
            continue
        # `2>&1`, `&>` and `>|` keep their `&` and `|`
        near = safe[i - 1 : i] + (safe[i + 1 : i + 2] if c == "&" else "")
        if c not in ";&|\n()" or c in "&|" and ">" in near:
            continue
        # a `cd` before a lone `&` or `|` runs in its own process; one after `cd … ||` runs only when that cd failed
        lone = c in "&|" and c not in safe[i - 1 : i] + safe[i + 1 : i + 2]
        parts, start = [text[start:i]], i + 1
        for name in dict.fromkeys(m[1] or m[2] for m in NAME.finditer(parts[0])):
            grown = (named(p, {name: [v]}, staged) for p in parts for v in names.get(name, ()))
            # shortcut: a statement's first 64 readings; raise it if a loop reaches a source tree only after them
            parts = list(dict.fromkeys(filter(None, islice(grown, 64)))) or parts
        for part in parts:
            moved = statement(kit, part, here, out, bodies, depth, piped, staged)
        if re.search(r"=|\b(?:for|while|until|done|read)\b", part):
            follow(kit, parts, names, opened)
        # a `cat` piped on hands the next statement the text a `git apply` or `patch` reads on stdin, read only then
        # a line break after `|` leaves a blank statement, which hands the piped text on to the next line
        if part.strip() or not piped:
            piped = (lambda p=part, h=here: cat_text(kit, p, h, bodies, staged)) if c == "|" and lone else None
        target = cat_target(kit, part, here)
        if target and here:
            # a patch file a `cat >` writes is not on disk yet when the hook runs, so a later read takes its text, read only then
            path = os.path.normpath(os.path.join(here, os.path.expanduser(target)))
            staged[path] = lambda p=part, h=here, before=dict(staged): cat_text(kit, p, h, bodies, before)
        made = diff_target(kit, part, here)
        if made and here:
            path = os.path.normpath(os.path.join(here, os.path.expanduser(made[0])))
            staged[path] = lambda w=made[1], h=here: diff_text(w, h)
        here = here if lone or orelse else moved
        prev = part if part.strip() else prev
        # a line break after `||` leaves a blank statement, which keeps the `||` for the next line
        orelse = orelse if c == "\n" and not part.strip() else c == "|" and safe[i - 1 : i] == "|" and is_cd(kit, prev)
        if c == "(":
            stack.append(here)
        elif c == ")" and stack:
            here = stack.pop()
    # shortcut: 2,000,000 characters of bodies, so ones nested by the thousand end in time; raise it if a script holds more
    spare = 2_000_000
    # a body read here may define more
    for f in every if not depth else []:
        body = f["text"][f["span"]]
        spare -= len(body)
        if not f["read"] and spare > 0:
            walk(kit, named(body, {}, staged) or body, f["here"], out, depth + CALL, bodies, staged)
    if depth:
        # what a function, a substitution or a shell string sets stays in it
        names.clear()
        names.update(outer)
    return here


def functions(safe):
    """Each function a command defines, by the offset of its head: its name, and the start and end of its body."""
    shut, opened = {}, {"{": [], "(": []}
    for i, c in enumerate(safe):
        if c in opened:
            opened[c].append(i)
        elif c in "})" and opened["{" if c == "}" else "("]:
            shut[opened["{" if c == "}" else "("].pop()] = i
    heads = [(m, m.end() - 1) for m in FUNCTION.finditer(safe) if m.end() - 1 in shut]
    # a `( … )` body keeps its parentheses, so a `cd` in it stays in it
    return {m.start(): (m[1] or m[2], at + (safe[at] == "{"), shut[at] + (safe[at] == "(")) for m, at in heads}


def follow(kit, parts, names, opened):
    """Follows one statement, given in each of its readings, into the names: a `for` or an assignment sets one; a `read`, a
    value not known and the end of its loop drop it."""
    lines = [list(dropwhile(lambda w: w in KEYWORDS - LOOPS, kit.shell_words(p) or [])) for p in parts]
    words, run = lines[0], launched(lines[0])
    values = {w: [] for w in run[1:]} if run[:1] == ["read"] else {}
    if words[:1] == ["for"] and words[2:3] == ["in"]:
        values[words[1]] = [w for line in lines for w in line[3:]]
    if words and words[0] in LOOPS | {"for"}:
        opened.append(words[1] if len(words) > 1 else "")
    elif words[:1] == ["done"] and opened:
        values[opened.pop()] = []
    if not run or run[0] in DECLARES:
        for w in (w for line in lines for w in line if ASSIGN_WORD.match(w)):
            name, _, value = w.partition("=")
            values.setdefault(name, []).append(value)
    for name, found in values.items():
        names[name] = [v for v in found if v and not re.search(r"[$`]", v)][:64]


def named(text, names, staged):
    """The text with each variable in names set to its words, escaped for where it stands; single-quoted text stays.
    None once the command has too much to read by name."""
    size = {name: sum(map(len, words)) for name, words in names.items()}
    staged[SPENT] = staged.get(SPENT, 0) + len(text) + sum(size.get(m[1] or m[2], 0) for m in NAME.finditer(text))
    # shortcut: 100,000 characters, so calls and loops that multiply end in time; raise it if a script needs more
    if staged[SPENT] > 100_000:
        return None

    def put(m, special, gap):
        words = names.get(m[1] or m[2])
        if words is None and m[3] is not None and m[2].isdigit():
            words = [m[3]]
        return m[0] if words is None else gap.join(re.sub(special, r"\\\g<0>", w) for w in words)

    def piece(m):
        if m[0][0] == '"':
            return NAME.sub(lambda n: put(n, r'["\\`]', '" "'), m[0])
        return put(m, r"[\s\"'\\`;&|()<>#]", " ") if m[0][0] == "$" else m[0]

    return NAME_OR_QUOTED.sub(piece, text)


def command_words(kit, part):
    """The words of one statement from its command on, its keywords and wrappers dropped."""
    words = [w for w in kit.shell_words(part) or [] if w not in KEYWORDS]
    while words and words[0] in WRAPPERS | {"builtin"}:
        words = words[1:]
    return words


def cat_words(kit, part, here):
    """A `cat` statement's words as the shell hands them over: variables set, wrappers with their options dropped."""
    words = unwrapped(kit.shell_words(os.path.expandvars(held_pwd(part, here or UNKNOWN))) or [])
    return [words[0].rsplit("/", 1)[-1]] + words[1:] if words else words


def is_cd(kit, part):
    """True when the statement is a `cd` or `pushd` whose success skips a following `||`; a `!` flips that."""
    raw = [w for w in kit.shell_words(part) or [] if w not in KEYWORDS - {"!"}]
    return raw[:1] != ["!"] and command_words(kit, part)[:1] in (["cd"], ["pushd"])


def cat_text(kit, part, here, bodies, staged=None):
    """What a `cat` statement prints: its heredocs whole and its files' patch header lines; None for any other statement."""
    words = cat_words(kit, part, here)
    if words[:1] != ["cat"] or here is None:
        return None
    files = [w for n, w in enumerate(words) if n and w[:1] not in "-<>" and "\0" not in w and words[n - 1][:1] != ">"]
    docs = [bodies[int(n)] for n in re.findall(r"\0(\d+)\0", part)]
    return "".join(docs + [read_text(os.path.join(here, e), staged) for f in files for e in expanded(here, f)])


def cat_target(kit, part, here):
    """The file a `cat` statement writes with `>`, or None."""
    words = cat_words(kit, part, here)
    outs = [words[n + 1] for n, w in enumerate(words[:-1]) if w in (">", ">|")] if words[:1] == ["cat"] else []
    return outs[-1] if outs else None


def diff_target(kit, part, here):
    """The file a `git diff` or `git show` statement writes with `>`, with the words that print it; None for any other."""
    words = cat_words(kit, part, here)
    k = 1
    while words[:1] == ["git"] and k < len(words) and words[k] in ("-C", "--no-pager"):
        k += 2 if words[k] == "-C" else 1
    outs = [n for n, w in enumerate(words[:-1]) if w in (">", ">|")]
    if words[k : k + 1] not in (["diff"], ["show"]) or not outs or words[:1] != ["git"]:
        return None
    printed = words[: next(n for n, w in enumerate(words) if re.match(r"\d*[<>&]", w))]
    return words[outs[-1] + 1], printed[:k] + [printed[k], "--no-ext-diff", "--no-textconv", "--no-color"] + printed[
        k + 1 :
    ]


def diff_text(words, here):
    """What a `git diff` or `git show` prints, run read-only: its patch, empty when it fails or writes a file itself."""
    if any(w.startswith("--output") for w in words) or not os.path.isdir(here):
        return ""
    try:
        return subprocess.run(words, cwd=here, capture_output=True, text=True, errors="replace", timeout=10).stdout
    except OSError, subprocess.TimeoutExpired:
        return ""


def moved_to(words, here):
    """The folder a `cd` or `pushd` leaves the shell in, None when unknown."""
    args = [w for w in words[1:] if w == "-" or not w.startswith("-")]
    to = os.path.expanduser(os.path.expandvars(PWD.sub(lambda _: here or UNKNOWN, args[0] if args else "~")))
    if to == "-" or "$" in to or "\0" in to or here is None and not os.path.isabs(to):
        return None
    # `cd -P` resolves symlinks as the kernel does; a plain `cd` drops a `..` by name
    modes = [c for w in words[1:] if w.startswith("-") and w not in ("-", "--") for c in w if c in "LP"]
    return (os.path.realpath if modes[-1:] == ["P"] else os.path.normpath)(os.path.join(here or "/", to))


def statement(kit, part, here, out, bodies, depth, piped=None, staged=None):
    """Adds the code paths one statement writes to out, resolved in folder here; returns the folder after it, None when unknown."""
    words = command_words(kit, part)
    if words[:1] == ["popd"]:
        return None
    if words[:1] in (["cd"], ["pushd"]):
        return moved_to(words, here)
    # single-quoted text is not substituted, but a quoted heredoc tag must reach the substitution's own walk
    unquoted = re.sub(r"(<<-?\s*'[^'\n]*')|'[^']*'", lambda m: m.group(1) or "''", part)
    for body in [a or b for a, b in SUBST.findall(unquoted)] if depth < 3 else []:
        walk(kit, body, here, out, depth + 1, bodies, staged)
    now, after = here or UNKNOWN, here
    typed = SUBST.sub(UNKNOWN, re.sub(r"\0\d+\0", "", held_pwd(part, now)))
    defined = (staged or {}).get(FUNCTIONS, {})
    call = launched(unredirected(kit, kit.shell_words(typed) or [])) if defined else []
    if call[:1] == ["eval"]:
        call = launched(kit.shell_words(" ".join(call[1:])) or [])
    if call and call[0] in defined and depth < 3:
        f, args, fed = defined[call[0]], call[1:], re.findall(r"\0(\d+)\0", part)
        raw, names = f["text"][f["span"]], {str(n): [a] for n, a in enumerate(args, 1)}
        body = named(raw, names | {"@": args, "*": args}, staged)
        # with too much read by name, a body is still read once as it stands
        if body is not None or not f["read"]:
            f["read"] = True
            stdin = (lambda: "".join(bodies[int(n)] for n in fed)) if fed else piped
            after = walk(kit, raw if body is None else body, here, out, depth + CALL, bodies, staged, stdin)
    tags = [
        PWD.sub(HELD_PWD, bodies[int(n)]) if quote else held_pwd(bodies[int(n)], now, quotes=False)
        # a heredoc inside a substitution belongs to the substitution's own walk
        for quote, n in re.findall(r"<<-?\s*(\\?['\"]?)[^'\"\s\0]+['\"]?\0(\d+)\0", SUBST.sub(UNKNOWN, part))
    ]
    line = typed + "".join(tags)
    found, inner, words = written(kit, line, here, piped, staged)
    for body in inner if depth < 3 else []:
        walk(kit, body.replace(HELD_PWD, "${PWD}"), here, out, depth + 1, bodies, staged)
    # only a shell word is expanded: a fallback's match in quoted text or a path read from a script stays literal
    found = [(os.path.expandvars(t.strip("()`").replace(HELD_PWD, here or UNKNOWN)), t in words) for t in found if t]
    for word, p in ((w, p) for t, w in found for p in (expanded(here, t) if w else [os.path.expanduser(t)])):
        # a folder in a variable still unset here is known only at run time; a name in one still lands in its folder
        if (
            # a Python loop over a folder writes `<folder>/*`, files of any kind
            (kit.SOURCE_CODE.search(p) or TEXT.search(p) or not word and p.endswith("/*"))
            and "$" not in (os.path.dirname(p) or p)
            and "\0" not in p
            and (here or os.path.isabs(p))
        ):
            # no normpath: the kernel resolves a `..` after a symlink physically, and main's realpath does the same
            out.add(os.path.join(here or "/", p.replace(UNKNOWN, "*")))
    return after


def written(kit, command, here=None, piped=None, staged=None):
    """The files a command line writes (redirect and `tee` targets, `sed -i` operands, Python writes, in-place, copy and patch
    targets), the shell scripts it runs (`sh -c` strings, shell heredocs and script files, which the caller walks for their own
    `cd`), and the line's shell words."""
    live = os.path.expandvars(kit.expand_vars(kit.unheredoc(command)))
    found, inner = redirects(kit, live)
    sed = list(kit.sed_files(live))
    found += sed
    # sed_files' every-word fallback hands back the `sed` word itself; its words, a quoted `-name '*.ts'` too, stay literal
    literal = set(sed) if any(w.rsplit("/", 1)[-1] in ("sed", "gsed") for w in sed) else set()
    docs = [(body, command[command.rfind("\n", 0, at) + 1 : at]) for at, _, body, _, _ in kit.heredocs(command)]
    found += copies(kit, live, here, [body for body, _ in docs], piped, staged)
    words = kit.shell_words(live) or []
    fed = [(body, doc_runner(kit, at)) for body, at in docs]
    fed += [(words[i + 1], runner(kit, words[:i])) for i, w in enumerate(words[:-1]) if w == "<<<"]
    # a `cat` piped into a shell or a Python hands it its script
    fed += [(piped() or "", runner(kit, words))] if piped else []
    files = script_files(kit, words, here, staged)
    inner += [body for body, kind in fed + files if kind == "sh"]
    scripts = [(body, False) for body, kind in fed if kind == "py"] + [(s, False) for s in kit.python_c_scripts(live)]
    # a script file is often a test that fills a temp folder, so a path with no known folder is not taken from here
    for src, rooted in scripts + [(body, True) for body, kind in files if kind == "py"]:
        targets = kit.py_targets(src, rooted)
        found += [t for t in targets if t] if targets is not None else [a or b for a, b in kit.WRITE_CALL.findall(src)]
    return found, inner, set(kit.shell_words(live) or ()) - literal


def copies(kit, line, here, bodies, piped=None, staged=None):
    """The files `perl -i`, `ruby -i`, `cp`, `install`, `git apply` and `patch` write on a command line; bodies are its heredocs,
    piped gives the text a `cat` pipes in, and staged the patch files written earlier in the command."""
    out, seg, skip = [], [], False
    for w in (kit.shell_words(line) or []) + [";"]:
        if skip:
            skip = False
        elif kit.is_op(w) and ">" in w:
            # an output redirect leaves the command whole: drop its fd number and its target
            seg, skip = (seg[:-1] if seg[-1:] and seg[-1].isdigit() else seg), True
        elif not kit.is_op(w) or w == "<":
            seg.append(w)
        else:
            # a leading `< file` feeds the command after it
            seg = unwrapped(seg[2:] + seg[:2] if seg[:1] == ["<"] else seg)
            name, args = (seg[0].rsplit("/", 1)[-1], seg[1:]) if seg else ("", [])
            # only a patch tool reads the file a `<` names; for the rest it is no operand
            plain = [a for n, a in enumerate(args) if a != "<" and args[n - 1 : n] != ["<"]]
            if name in INPLACE:
                out += in_place(plain, INPLACE[name])
            elif (
                (name == "mkdir" or name == "install" and any(re.match(r"-[^-BDfghlMmNoT]*d", a) for a in plain))
                and here
                and staged is not None
            ):
                made = [os.path.join(here, e) for a in plain if a[:1] != "-" for e in expanded(here, a)]
                staged.setdefault(MADE, set()).update(map(os.path.normpath, made))
            elif name in ("cp", "install"):
                out += copied(name, plain, here, (staged or {}).get(MADE, ()))
            elif name in ("git", "patch"):
                out += patched(name, args, here, bodies + ([piped() or ""] if piped and not bodies else []), staged)
            seg = []
    return out


def unwrapped(seg):
    """The command words after any keyword, assignment and wrapper, with the wrapper's options and duration."""
    wrapper = ""
    while seg:
        w, name = seg[0], seg[0].rsplit("/", 1)[-1]
        if (w in KEYWORDS and not wrapper) or ASSIGN_WORD.match(w) or name in WRAPPERS:
            wrapper = name if name in WRAPPERS else wrapper
        elif not (wrapper and (w.startswith("-") or DURATION.fullmatch(w))):
            break
        seg = seg[2:] if wrapper and valued_wrapper_option(wrapper, w) else seg[1:]
    return seg


def valued_wrapper_option(wrapper, w):
    """Whether a wrapper's option takes the next word as its value; `time -p` and `sudo -n` take none."""
    # `-0I {}`: xargs takes its flags and one valued option in one word
    if wrapper == "xargs" and re.fullmatch(r"-[0oprtx]*[EIJLRSPadns]", w):
        return True
    return w in WRAPPER_VALUED and (wrapper, w) not in FLAG_ONLY


def in_place(args, letters):
    """The files a perl or ruby call rewrites: none without an `i` in an option cluster, else the operands after its script."""
    scripts, nexts, glued, option = letters
    files, script, on, skip = [], False, False, False
    for a in args:
        if skip or files or not a.startswith("-") or a == "-":
            files += [] if skip else [a]
            skip = False
            continue
        if a.startswith("--"):
            skip = a in LONG_VALUED
            continue
        for m in re.finditer(option, a[1:]):
            if (c := m.group()) in "i" + scripts + nexts + glued:
                on, script = on or c == "i", script or c in scripts
                skip = c in scripts + nexts and m.end() + 1 == len(a)
                break
    return (files if script else files[1:]) if on else []


def copied(name, args, here, made=()):
    """The files a `cp` or `install` writes: each source's name inside a target folder, else the target itself."""
    target, ops, skip = None, [], False
    # the option letters that take a value, by the macOS and the GNU man pages
    valued = {"install": "BDfghlMmNoT", "cp": ""} if sys.platform == "darwin" else {"install": "gmoS", "cp": "S"}
    for k, a in enumerate(args):
        if skip:
            skip = False
        elif a in ("-t", "--target-directory"):
            target, skip = args[k + 1] if k + 1 < len(args) else None, True
        elif a.startswith("--target-directory="):
            target = a.split("=", 1)[1]
        elif a[:1] == "-" and a[1:2] not in ("", "-"):
            # in a cluster such as `-cm 644` the first letter that takes a value takes the rest, or the next word
            letter = next((n for n, c in enumerate(a[1:], 1) if c in valued[name]), 0)
            skip = letter == len(a) - 1
        elif not a.startswith("-") or a == "-":
            ops.append(a)
    ops = [e for s in ops for e in expanded(here, s)]
    if target is None and len(ops) > 1:
        *ops, target = ops
    if any(re.fullmatch(r"-[^-]*[rRa][^-]*|--recursive|--archive", a) for a in args):
        # a folder copy is a scaffold step the ruling leaves out, whatever its name
        ops = [s for s in ops if not os.path.isdir(os.path.join(here or "/", os.path.expanduser(s)))]
    if target is None or not ops:
        return []
    where = os.path.join(here or "/", os.path.expanduser(target))
    inside = [os.path.join(target, os.path.basename(s.rstrip("/"))) for s in ops]
    # a folder an earlier `mkdir` of the same command makes is not on disk yet when the hook runs
    folder = any(m == os.path.normpath(where) or m.startswith(os.path.normpath(where) + "/") for m in made)
    return inside if target.endswith("/") or len(ops) > 1 or os.path.isdir(where) or folder else [target]


def expanded(here, word):
    """The words the shell makes of one word: each `{a,b}` brace, then a glob's matches; an unmatched `*` or `?` names nothing, an unmatched `[` stays as typed."""
    done, todo = [], [word]
    while todo and len(done) + len(todo) <= 4096:
        w = todo.pop(0)
        m = BRACE.search(w)
        todo += [w[: m.start()] + p + w[m.end() :] for p in m.group(1).split(",")] if m else []
        done += [] if m else [w]
    out = []
    # past the cap the word is left unresolved, as an unset variable is
    for w in map(os.path.expanduser, [word] if todo else done):
        # a quoted `[id]` folder is a name, not a class
        pattern = re.search(r"[*?[]", w) and (here or os.path.isabs(w))
        # the shell's `[^a]` is Python's `[!a]`
        tries = [w.replace("[^", "[!")] + [w.replace("[", "[[]")] * ("[" in w) if pattern else []
        hits = next((h for t in tries if (h := list(islice(globbed(here, t), 10000)))), [])
        # a `*` or `?` that matches nothing writes nothing; a bracket word may be a new file's literal name
        out += sorted(map(str, hits)) or ([] if pattern and re.search(r"[*?]", w) else [w])
    return out


def globbed(here, word):
    """The paths a glob word matches, its literal folders reached as the kernel reaches them, links such as /var included."""
    parts = word.split("/")
    k = next(i for i, p in enumerate(parts) if re.search(r"[*?[]", p))
    # `/*.ts` keeps its root: its literal part is the empty name before the first slash
    root = Path(here or "/", "/".join(parts[:k]) or ("/" if word.startswith("/") else ""))
    pattern = "/".join(parts[k:])
    if "**" not in pattern:
        return root.glob(pattern)
    return walked(root, pattern)


def walked(root, pattern):
    """A `**` glob as zsh reads it: no linked or dot folder entered, nor a build folder, whose files the gate never refuses."""
    for folder, dirs, files in root.walk():
        dirs[:] = [d for d in dirs if d[:1] != "." and d not in BUILT]
        yield from (folder / n for n in dirs + files if (folder / n).relative_to(root).full_match(pattern))


@cache
def repo_top(at):
    return subprocess.run(
        ["git", "-C", at, "rev-parse", "--show-toplevel"], capture_output=True, text=True
    ).stdout.strip()


def patched(name, args, here, bodies, staged=None):
    """The files a `git apply` or `patch` writes, from the paths its patch names; none in a mode that writes nothing."""
    quiet = {"--check", "--stat", "--numstat", "--summary", "--cached", "--dry-run"} & set(args)
    # patch's `-C` (its dry run) may sit in a cluster, after letters that take no value
    quiet |= {a for a in args if name == "patch" and re.fullmatch(r"-[^-BDFVYdgiopruxz]*C.*", a)}
    if here is None or quiet and "--apply" not in args:
        return []
    at, k = here, 0
    while name == "git" and k < len(args) and args[k].startswith("-"):
        at = os.path.join(here, os.path.expanduser(args[k + 1])) if args[k] == "-C" and k + 1 < len(args) else at
        k += 2 if args[k] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace") else 1
    if name == "git" and args[k : k + 1] != ["apply"]:
        return []
    rest, opts, pos, n = (args[k + 1 :] if name == "git" else args), {}, [], 0
    while n < len(rest):
        a = rest[n]
        key, _, val = a.partition("=") if a.startswith("--") else (a[:2], "", a[2:])
        # in a cluster such as `-Ri x.patch` the first letter that takes a value takes the rest
        cluster = a[:1] == "-" and a[1:2] not in ("", "-")
        j = next((j for j in range(2, len(a)) if "-" + a[j] in PATCH_VALUED), 0) if cluster else 0
        key, val = ("-" + a[j], a[j + 1 :]) if j and key not in PATCH_VALUED else (key, val)
        if name == "git" and key in GIT_APPLY_VALUED:
            n += 0 if val else 1
        elif a == "<" or (name == "patch" and key in PATCH_VALUED):
            if not val and n + 1 < len(rest):
                val, n = rest[n + 1], n + 1
            opts[PATCH_VALUED.get(key, a)] = val
        elif not a.startswith("-") or a == "-":
            pos.append(a)
        n += 1
    at = os.path.join(here, os.path.expanduser(opts["-d"])) if opts.get("-d") else at
    if name == "patch" and (opts.get("-o") or pos):
        # `patch FILE [PATCHFILE]` writes FILE, and `-o FILE` writes FILE, whatever the patch names
        return [os.path.join(at, os.path.expanduser(opts.get("-o") or pos[0]))]
    # a `-` names stdin: the piped or heredoc patch
    files = [opts["-i"]] if opts.get("-i") else pos if name == "git" else []
    named = [os.path.join(at, e) for p in files if p != "-" for e in expanded(at, p)]
    named += [os.path.join(here, e) for e in expanded(here, opts["<"])] if opts.get("<") else []
    texts = [read_text(p, staged) for p in named] if named else bodies
    if name == "git":
        at = repo_top(at) or at
    # a name runs to the tab before a timestamp or to the line's end, so it may hold spaces
    text = "\n".join(texts)
    # a header is a `---` line with its `+++` line; a lone `---` is a removed line of a hunk
    pairs = re.findall(r"(?m)^--- ([^\t\r\n]+).*\n\+\+\+ ([^\t\r\n]+)", text)
    reverse = any(a == "--reverse" or re.fullmatch(r"-[A-Za-z]*R\w*", a) for a in args)
    # a pair whose written side, the old one when reversed, is /dev/null deletes a file, as `rm` does
    pairs = [(new, old) if reverse else (old, new) for old, new in ((o.rstrip(), n.rstrip()) for o, n in pairs)]
    names = [n for old, new in pairs if new != "/dev/null" for n in (old, new) if n != "/dev/null"]
    # a git copy or a new empty file names its target only on the `diff --git` line; a rename or a mode change writes none
    names += re.findall(
        r"(?m)^diff --git .* (b/[^\r\n]+)\n(?=(?:(?!diff --git )[^\n]*\n)*?(?:new file mode|copy from))", text
    ) * (not reverse)
    return [os.path.join(at, p[2:] if p[:2] in ("a/", "b/") else p) for p in names]


def read_text(path, staged=None):
    """A regular file's patch header lines, or the text the command wrote to it earlier; a device or a FIFO would block the hook."""
    if staged and os.path.normpath(path) in staged:
        return staged[os.path.normpath(path)]() or ""
    try:
        if not os.path.isfile(path):
            return ""
        with open(path, errors="replace") as f:
            # a bounded read, so a file with no newline is never held whole
            lines = iter(lambda: f.readline(1 << 16), "")
            heads = ("---", "+++", "diff --git ", "new file mode", "copy from")
            return "".join(line for line in lines if line.startswith(heads))
    except OSError:
        return ""


def redirects(kit, line):
    """The targets of each `>` operator and `tee` operand, and the strings `sh -c` runs; a quoted `>` is text."""
    text, safe = uncommented(line)
    words, safe = kit.shell_words(text), kit.shell_words(safe)
    if words is None or safe is None or len(words) != len(safe):
        return [a or b for a, b in kit.TARGETS.findall(text)], []
    out, inner, start, wrapped, valued = [], [], True, "", False
    for i, w in enumerate(words):
        op = kit.is_op(safe[i])
        nxt = words[i + 1] if i + 1 < len(words) else ""
        name = w.rsplit("/", 1)[-1]
        if op and ">" in w and not w.endswith("&") and not kit.is_op(nxt):
            out.append(nxt)
        elif start and name == "tee":
            out += [t for t in words[i + 1 :][: next_op(kit, words[i + 1 :])] if not t.startswith("-")]
        elif kit.shell_c(words, i) and nxt:
            inner.append(nxt)
        # a wrapper with its options and duration, or an assignment, leaves the next word in command position
        keep = False
        if start and not op:
            if valued:
                keep, valued = True, False
            elif w in KEYWORDS and not wrapped:
                keep = True
            elif name in WRAPPERS or ASSIGN_WORD.match(w):
                keep, wrapped = True, name if name in WRAPPERS else wrapped
            elif wrapped and w.startswith("-"):
                keep, valued = True, valued_wrapper_option(wrapped, w)
            elif wrapped and DURATION.fullmatch(w):
                keep = True
        start = (op and w not in (">", ">>", ">|", "&>", "<")) or keep
        wrapped = "" if op else wrapped
    return out, inner


def held_pwd(text, now, quotes=True):
    """text with each `$PWD` form set to folder now where the outer shell expands it, and held for an inner shell
    where a backslash or, when quotes count, single quotes defer it; a heredoc body passes quotes=False."""
    out, quote, i = [], None, 0
    while i < len(text):
        c = text[i]
        if c == "\\" and quote != "'":
            m = PWD.match(text, i + 1)
            out.append(HELD_PWD if m else text[i : i + 2])
            i = m.end() if m else i + 2
            continue
        m = PWD.match(text, i)
        if m:
            out.append(HELD_PWD if quote == "'" else now)
            i = m.end()
            continue
        if quotes and quote is None and c in "'\"":
            quote = c
        elif quotes and c == quote:
            quote = None
        out.append(c)
        i += 1
    return "".join(out)


def uncommented(line):
    """The line without its comments, and a copy with each operator character and brace inside quotes made `_`,
    since shlex drops the quotes that made it text and reads a comment as words."""
    text, safe, quote, i, boundary = [], [], None, 0, True
    while i < len(line):
        c = line[i]
        if c == "\\" and quote != "'" and i + 1 < len(line):
            text.append(line[i : i + 2])
            safe.append(c + ("_" if line[i + 1] in "<>|;&(){}" else line[i + 1]))
            i, boundary = i + 2, False
            continue
        if quote is None and c == "#" and boundary:
            end = line.find("\n", i)
            i = len(line) if end < 0 else end
            continue
        if quote is None and c in "'\"":
            quote = c
        elif c == quote:
            quote = None
        text.append(c)
        safe.append("_" if quote and c in "<>|;&(){}\n" else c)
        boundary = quote is None and c in " \t\n;&|()"
        i += 1
    return "".join(text), "".join(safe)


def doc_runner(kit, at):
    """`sh` or `py` when the command a heredoc feeds is a shell or a Python that reads its script from stdin."""
    return runner(kit, kit.shell_words(at) or [])


def runner(kit, words):
    """`sh` or `py` when the last command of these words is a shell or a Python reading its script from stdin."""
    words = unredirected(kit, words)
    rest = launched(words[max((i for i, w in enumerate(words) if kit.is_op(w)), default=-1) + 1 :])
    if not rest:
        return None
    if rest[0] == "-":
        return "py"
    name = rest[0].rsplit("/", 1)[-1]
    # options up to the first operand; `-`, or a shell's `-s`, before it means the script still comes from stdin
    opts = list(takewhile(lambda a: a.startswith("-"), rest[1:]))
    if len(opts) < len(rest) - 1 and not ({"-", "-s"} if name in SHELLS else {"-"}) & set(opts):
        return None
    if name in SHELLS and any(re.fullmatch(r"-\w*n\w*", o) for o in takewhile(lambda o: o != "--", opts)):
        # `-n` only checks the script
        return None
    return "sh" if name in SHELLS else "py" if PYTHON.fullmatch(name) else None


def is_redirect(kit, word):
    return kit.is_op(word) and ("<" in word or ">" in word)


def unredirected(kit, words):
    """The words without their redirects, each with its descriptor number and its target."""
    rest, i = [], 0
    while i < len(words):
        if is_redirect(kit, words[i]):
            i += 2
        elif words[i].isdigit() and i + 1 < len(words) and is_redirect(kit, words[i + 1]):
            i += 3
        else:
            rest.append(words[i])
            i += 1
    return rest


def launched(rest):
    """The words from the program on, past keywords, assignments, wrappers and `uv run`; a lone `-` is `uv run`'s stdin script."""
    while rest and (rest[0] in KEYWORDS or ASSIGN_WORD.match(rest[0])):
        rest = rest[1:]
    while rest and (rest[:2] == ["uv", "run"] or rest[0].rsplit("/", 1)[-1] in WRAPPERS | {"builtin"}):
        if rest[:2] == ["uv", "run"]:
            rest = rest[2:]
            while rest and rest[0].startswith("-") and rest[0] != "-":
                rest = rest[2:] if rest[0] in UV_VALUED else rest[1:]
            continue
        wrapper, rest = rest[0].rsplit("/", 1)[-1], rest[1:]
        while rest and (rest[0].startswith("-") or DURATION.fullmatch(rest[0]) or ASSIGN_WORD.match(rest[0])):
            rest = rest[2:] if valued_wrapper_option(wrapper, rest[0]) else rest[1:]
    return rest


def script_files(kit, words, here, staged):
    """The text of each script file a command line runs, with `sh` or `py`; one kept in a source tree is that tree's tool."""
    out, seg = [], []
    for w in [*words, ";"]:
        if not kit.is_op(w) or is_redirect(kit, w):
            seg.append(w)
            continue
        fed = next((os.path.expanduser(b) for a, b in zip(seg, seg[1:]) if a == "<"), None)
        if fed and (here or os.path.isabs(fed)) and runner(kit, seg):
            # an interpreter with no script of its own runs what a `<` feeds it
            out.append((script_text(os.path.join(here or "/", fed), staged), runner(kit, seg)))
        seg, args = [], launched(unredirected(kit, seg))
        name = args[0].rsplit("/", 1)[-1] if args else ""
        kind = "sh" if name in SHELLS | {"source", "."} else "py" if PYTHON.fullmatch(name) else None
        args = args[1:] if kind else args
        # `-c` and `-m` run no script file, and a shell's `-n` only checks one
        idle, valued = (r"-\w*[cn]\w*", r"[-+]\w*[oO]|--rcfile|--init-file") if kind == "sh" else (r"-[cm].*", r"-[WX]")
        while args and args[0][:1] in ("-", "+") and not re.fullmatch(idle, args[0]):
            args = args[2:] if re.fullmatch(valued, args[0]) else args[1:]
        script = os.path.expanduser(args[0]) if args else "-"
        kind = kind or {".py": "py", ".sh": "sh"}.get(os.path.splitext(script)[1])
        if kind and script[:1] != "-" and (here or os.path.isabs(script)):
            out.append((script_text(os.path.join(here or "/", script), staged), kind))
    return out


def script_text(path, staged):
    """The text of a script outside every source tree, or what the command wrote to it earlier; empty when there is none."""
    if SOURCE_ROOT.search(os.path.realpath(path)):
        return ""
    if staged and os.path.normpath(path) in staged:
        return staged[os.path.normpath(path)]() or ""
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > 1 << 20:
            return ""
        with open(path, errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def fed_files(kit, command, here):
    """The files an in-place edit takes from a listing, through `find -exec`, `xargs`, a `$(…)`, a loop or a variable; a folder
    listing is named `<folder>/<pattern>`."""
    # an escaped `;` or parenthesis is a word of its `find`, which ends no statement
    text = re.sub(r"\0\d+\0|\x01|\\[\n()]", " ", kit.unheredoc(command)).replace("\\;", " + ")
    # a shell string in double quotes keeps the backslash of its `\$f`, or of the value already filled in for it
    text, _ = uncommented(re.sub(r"\\(?=[\w./~@+]|\$\{?\w)", "", text))
    if not re.search(r"\b(?:g?sed|perl|ruby)\b", text):
        return set()
    text = PWD.sub(lambda _: here or UNKNOWN, text)
    # the environment's values go in first, since an assignment may hold one
    known = os.environ.keys() - set(re.findall(r"\b(\w+)=", text))
    text = ENV.sub(lambda m: os.environ[m[1] or m[2]] if (m[1] or m[2]) in known else m[0], text)
    text = os.path.expandvars(kit.expand_vars(text))
    line, bodies, last = "", [], 0
    for start, end, body in substitutions(text):
        line, last = line + text[last:start], end
        if body is None:
            line += "''"
            continue
        bodies.append(body)
        # a \x01 marks where each body runs, so an edit in it is read from the folder the shell is in by then
        line += (piped_listing(kit, body, here) or UNKNOWN) + "\x01"
    steps = list(statements(kit, line + text[last:]))
    out, names, feed, at, outer, inner = set(), {}, "", [here], [], iter(bodies)

    def filled(word, fed=""):
        """The words one word stands for, once each slot in it takes the paths it is fed; none when a slot is not known."""
        heads, last = [""], 0
        for m in SLOT.finditer(word):
            values = (fed if m[0] == "{}" else names.get(m[1], "") if m[1] else m[0]).split("\0")[1:]
            if m[0][0] == "\0":
                values = [w for v in values for w in filled(v)]
            grown = (h + word[last : m.start()] + v for h in heads for v in values)
            # no path is longer than 4096, and a name that doubles itself grows without end
            heads, last = [h for h in islice(grown, 4096) if len(h) <= 4096], m.end()
        return [h + word[last:] for h in heads]

    def held(word):
        return "".join("\0" + v for v in filled(word))

    def listed(words):
        return listing([v for w in words for v in filled(w) or [w]], at[0])

    def stdin(seg):
        """The listing a `< <(…)` or a `<<<` feeds a statement, or an empty text."""
        return next((held(b) for a, b in zip(seg, seg[1:]) if a == "<<<" or a == "<" and b[:1] == "\0"), "")

    marks = ["".join(seg).count("\x01") for seg, _ in steps]
    steps = [([w.replace("\x01", "") for w in seg], op) for seg, op in steps]
    for k, (seg, op) in enumerate(steps):
        out |= {p for body in islice(inner, marks[k]) for a in at for p in fed_files(kit, body, a)}
        words = seg[next((i for i, w in enumerate(seg) if w not in KEYWORDS), len(seg)) :]
        run = launched(unredirected(kit, words))
        if run[:1] in (["cd"], ["pushd"]):
            at = [moved_to([*run[:-1], v], a) for a in at for v in filled(run[-1]) or run[-1:]][:64]
        elif run and os.path.basename(run[0]) in SHELLS:
            script = shell_string(run)
            out |= {p for a in at for p in fed_files(kit, script, a)}
        elif words[:1] == ["for"] and words[2:3] == ["in"]:
            names[words[1]] = "".join(map(held, words[3:]))
        elif run[:1] == ["read"]:
            # a loop's `< <(…)` stands after its `done`
            fed = stdin(seg) or feed or stdin(loop_end(steps[k:]))
            names.update((w, fed) for w in run[1:] if w[:1] != "-")
        declares = words[:1] and words[0] in DECLARES
        for w in dropwhile(lambda w: w[:1] == "-", words[1:]) if declares else words:
            name, eq, value = w.partition("=")
            if not eq or not ASSIGN_WORD.match(w):
                break
            names[name] = held(value) if SLOT.search(value) else ""
        fed = listed(words) if run and os.path.basename(run[0]) == "find" else feed or stdin(seg)
        found = {f for w in edited(kit, words) if SLOT.search(w) for f in filled(w, fed)}
        out |= {p for f in found for a in at for p in reached(f, a)}
        # a line break after `|` leaves an empty statement, which hands the listing on
        feed = (feed or listed(words)) if op in ("|", "|&") else feed if not seg else ""
        for c in op:
            if c == "(":
                outer.append(at)
            elif c == ")" and outer:
                at = outer.pop()
    return out


def statements(kit, text):
    """Each simple command of a line as its words, redirects included, with the operator after it."""
    seg = []
    for w in (kit.shell_words(text) or []) + [";"]:
        if kit.is_op(w) and not is_redirect(kit, w):
            yield seg, w
            seg = []
        else:
            seg.append(w)


def loop_end(steps):
    """The words of the `done` that ends the loop the first step stands in, each loop opened after it passed over."""
    depth = 0
    for seg, _ in steps:
        depth += sum(w in ("for", "while", "until") for w in takewhile(lambda w: w in KEYWORDS or w == "for", seg))
        depth -= seg[:1] == ["done"]
        if seg[:1] == ["done"] and depth < 1:
            return seg
    return []


def substitutions(text):
    """Each outer `$(…)`, `<(…)` and backtick substitution as (start, end, body), and each `$'…'` with a body of None;
    single quotes hide one, double quotes do not."""
    i, double = 0, False
    while m := OPENS.search(text, i):
        i = m.end()
        if m[0][:2] == "$'" and double:
            i = m.start() + 2
        elif m[0][:2] == "$'":
            yield m.start(), i, None
        elif m[0] == '"':
            double = not double
        elif m[0] == "'" and not double:
            i = text.find("'", i) + 1 or len(text)
        elif m[0] == "`" and (shut := text.find("`", i)) >= 0:
            yield m.start(), shut + 1, text[i:shut]
            i = shut + 1
        elif m[0][-1] == "(" and not (double and m[0] == "<(") and (body := BODY.match(text, i)):
            yield m.start(), body.end(), body[1]
            i = body.end()


def piped_listing(kit, body, here):
    """What the first command that lists files in a substitution's body lists; the stages after it only cut that down."""
    return next(filter(None, (listing(seg, here) for seg, _ in statements(kit, body))), "")


def shell_string(words):
    """The script a shell's `-c` runs, or an empty text."""
    script = next((b for a, b in zip(words, words[1:]) if re.fullmatch(r"-\w*c", a)), "")
    # the word split keeps the backslash of a `\$` or a backtick, which double quotes drop
    return re.sub(r"\\([$`])", r"\1", script)


def edited(kit, words):
    """The operands of each in-place edit a statement runs, itself, through `xargs` or `find -exec`, or in an `sh -c` string."""
    run = launched(words)
    before = words[: len(words) - len(run)]
    if "xargs" in map(os.path.basename, before):
        marks = [(re.match(r"-[0oprtx]*[IJ](.*)", a), b) for a, b in zip(before, before[1:] + [""])]
        mark = next((m[1] or b for m, b in marks if m), None)
        run = [w.replace(mark, "{}") for w in run] if mark else [*run, "{}"]
    out = []
    find = run and os.path.basename(run[0]) == "find"
    for cmd in [run[i + 1 :] for i, w in enumerate(run) if w in EXEC] if find else [run]:
        cmd = launched(cmd)
        name, args = (cmd[0].rsplit("/", 1)[-1], cmd[1:]) if cmd else ("", [])
        if name in EDITORS:
            if "sed" in name:
                # BSD sed takes the backup suffix as its own word: -i '' or -I .bak
                args = [
                    a for p, a in zip([""] + args, args) if not (re.fullmatch(r"-\w*[iI]", p) and a[:1] in ("", "."))
                ]
                args = [a.replace("I", "i") if re.fullmatch(r"-\w*I", a) else a for a in args]
                args = ["-i" if a.partition("=")[0] == "--in-place" else a for a in args]
            out += in_place(args, EDITORS[name])
        elif name in SHELLS:
            script = shell_string(args)
            # the string's own arguments, and a name that takes one, are what the listing hands it
            script = re.sub(r"\$(?:[@*\d]|\{[@*\d]\})", "{}", script) if "{}" in args else script
            took = re.findall(r"\b(\w+)=[\"']?\{\}|\bfor\s+(\w+)\s*(?:[;\n]|in\s+[\"']?\{\})", script)
            for n in {a or b for a, b in took}:
                script = re.sub(rf"\$(?:{n}\b|\{{{n}\}})", "{}", script)
            out += [w for seg, _ in statements(kit, script) for w in edited(kit, seg)]
    return out


def listing(words, here):
    """The files a command run in folder here lists, each path or `<folder>/**/<pattern>` after a NUL; empty for a command that lists none."""
    run = [w for w in launched(unredirected(kit, words)) if "\0" not in w]
    name, args = (run[0].rsplit("/", 1)[-1], run[1:]) if run else ("", [])
    if name == "git":
        while args and args[0].startswith("-"):
            # git prints names relative to its `-C` folder or its repository, and the edit reads them from the shell's own
            args = args[2:] if args[0] in ("-C", "-c") else args[1:]
        name, args = f"git {args[0]}" if args else "", args[1:]
    args = [re.sub(r"^(-i?)wholename$", r"\1path", a) for a in args]
    # every word after a `--` is an operand
    cut = args.index("--") if "--" in args else len(args)
    args, operands = args[:cut], args[cut + 1 :]
    pairs = list(zip(["", *args], args, [*args[1:], ""]))

    def values(*options):
        glued = [a.partition("=") for a in args]
        return [v for _, a, v in pairs if a in options] + [v for a, eq, v in glued if eq and a in options]

    # a listing that stops at its first level, or drops a source tree by name, reaches no source tree below its folder
    levels = values("-maxdepth", "--max-depth", "--maxdepth", "-d" if name == "rg" else "-depth")
    levels += [a[2:] for a in args if name == "rg" and a[:2] == "-d"]
    # `git grep` counts the levels below its folder, so its 1 reaches each folder's own files
    limited = ({"0"} if name == "git grep" else {"0", "1"}) & set(levels)
    dropped = values("--exclude-dir")
    if name == "find":
        while args and args[0] in ("-L", "-H", "-P", "-E", "-X", "-x", "-s"):
            args = args[1:]
        roots = list(takewhile(lambda w: w[:1] not in ("-", "(", "!"), args))
        # what stands before the last `-prune` is dropped, what follows it is listed
        kept = len(args) - args[::-1].index("-prune") if "-prune" in args else 0
        tests = [(i < kept or p in ("!", "-not"), a, v) for i, (p, a, v) in enumerate(pairs) if FIND_NAME.fullmatch(a)]
        dropped = [v for no, _, v in tests if no]
        # an `-iname` keeps its ending alone, since a glob on disk minds the case of the rest
        patterns = [
            re.sub(r"^.*(?=\.\w+$)", "*", v).lower() if a[:2] == "-i" else v
            for no, a, v in tests
            if "name" in a and not no
        ]
        # a `-path './docs/*'` lists that folder alone, unless an `-o` adds another
        under = [re.split(r"[*?[]", v)[0].rpartition("/")[0] for no, a, v in tests if "path" in a and not no]
        alone = under and all(u.strip("./") for u in under) and "-o" not in args[kept + 1 :]
        roots = under if alone else roots
    elif name in GREPS | {"git grep"}:
        flags = [a for a in args if a[:1] == "-"]
        short = "".join(a[1:] for a in flags if a[:2] != "--")
        tree = name in ("rg", "git grep") or set("rR") & set(short) or "--recursive" in flags
        if not tree and "l" not in short and "--files-with-matches" not in flags:
            return ""
        # grep takes a colour only after a `=`
        valued = [name == "rg" and p == "--color" or p != "--color" and GREP_VALUED.fullmatch(p) for p, _, _ in pairs]
        roots = [a for (_, a, _), v in zip(pairs, valued) if a[:1] != "-" and not v] + operands
        # without `-e` or `-f` the first word is the pattern
        given = any(re.match(r"-[A-Za-z]*[ef]|--(?:regexp|file|files)(?:=|$)", a) for a in flags)
        roots = roots if given else roots[1:]
        if not tree:
            # the operands are files
            return listed_as(roots)
        globs = values("--include", "--glob", "-g")
        dropped += [p[1:] for p in globs if p[:1] == "!"]
        patterns = [p for p in globs if p[:1] != "!"]
    elif name == "git ls-files":
        roots, patterns = [a for a in args if a[:1] != "-"] + operands, []
    elif name in ("git diff", "git show") and "--name-only" in args:
        named = [a for p, a, _ in pairs if a[:1] != "-" and p not in ("-S", "-G", "-O")]
        # without a `--`, git reads a glob or a word on disk as a path, and any other word as a revision
        paths = [
            a
            for a in named
            if re.match(r"[^:^~@{}]*[*?[]", a)
            or a[:1] != ":"
            and any(os.path.exists(os.path.join(here or "/", p)) for p in expanded(here, a))
        ]
        roots, patterns = operands or ([] if any("$" in a for a in named) else paths), []
    elif name in ("ls", "echo", "printf"):
        # `ls <folder>` prints bare names, `ls -d <folder>` the folder
        bare = name == "ls" and not any(re.match(r"-\w*d", a) for a in args)
        plain = [a for a in args if a[:1] != "-" and "%" not in a] + operands
        return listed_as([a if not bare or re.search(r"[*?]", a) or is_text(a) else "*" for a in plain or ["*"]])
    else:
        return ""
    drops = any(re.search(r"(?:^|[/{,])(?:source|bench|parts|agents)(?:[/},]|$)", d) for d in dropped)
    out = []
    for root in roots or ["."]:
        ends = patterns
        if name[:4] == "git " and re.search(r"[*?[]", root):
            # git matches a glob itself, in every folder below whatever `--max-depth` says: `*.log` is a name pattern
            limited, root, ends = False, re.split(r"[*?[]", root)[0].rpartition("/")[0] or ".", [root]
        # a pattern whose ending is open, such as `*` or `*.[jt]s`, may name a source file
        ends = ["*" if re.search(r"[*?\[\]{}]", p.rpartition(".")[2]) else p.rpartition("/")[2] for p in ends]
        # a second `/` after the `**` tells `reached` that the listing drops the source trees below its folder
        level = "" if limited else "**//" if drops else "**/"
        out += [root] if is_text(root) else [f"{root}/{level}{e}" for e in ends or ["*"] if root]
    return listed_as(out)


def listed_as(paths):
    """Listed paths as one text, each after a NUL; a character the shell would read stands as `?`."""
    return "".join("\0" + re.sub(r"[\s'\"\\;&|()<>`]", "?", p) for p in paths if p)


def is_text(path):
    return bool(kit.SOURCE_CODE.search(path) or TEXT.search(path))


def reached(path, here):
    """The source text a fed path names, seen from folder here; a folder above the source trees reaches the ones below it."""
    path = os.path.expanduser(path)
    if "$" in path or "\0" in path or here is None and not os.path.isabs(path):
        return []
    root, deep, name = os.path.join(here or "/", path).rpartition("/**/")
    spared, name = name[:1] == "/", name.lstrip("/") if deep else name
    names = []
    if not deep:
        # the shell expands the word as it does a direct edit's; a folder's own `/*` stands for what it lists
        names = [name] if path.endswith("/*") else expanded(here, name)
    # shortcut: the first 1000 matches of a glob, enough for any folder seen; raise it if one holds more
    for folder in expanded(here, root)[:1000] if deep else []:
        if SOURCE_ROOT.search(os.path.realpath(folder) + "/"):
            names.append(folder if os.path.isfile(folder) else f"{folder}/{name}")
            continue
        # shortcut: looks two levels down, enough from the folder that holds the workspaces; deepen if source moves further
        trees = [
            p
            for up in ("", "*/")
            for t in (() if spared else ("source", "bench", "parts", "agents", ".workspace/.wt"))
            for p in glob(f"{folder}/{up}{t}")
        ]
        trees = [t for t in trees if SOURCE_ROOT.search(os.path.realpath(t) + "/")]
        names += [f"{t}/{name}" for t in trees or [folder]]
    return [n for n in names if is_text(n) or n.endswith("/*")]


def next_op(kit, words):
    return next((k for k, w in enumerate(words) if kit.is_op(w)), len(words))


def main():
    data = json.load(sys.stdin)
    tool = data.get("tool_name")
    if data.get("hook_event_name") != "PreToolUse":
        return 0
    if tool == "Bash":
        paths = shell_paths(data)
        real = list(dict.fromkeys(os.path.realpath(p) for p in paths))
        source = [p for p in real if SOURCE_ROOT.search(p) and not GENERATED.search(p)]
        if source:
            deny(
                "Source files change only through the Edit and Write tools, never a shell write (the user's ruling of "
                f"2026-12-06): {', '.join(source[:5])}{f' and {len(source) - 5} more' if len(source) > 5 else ''}. "
                "Nothing ran; make the change with Edit or Write."
            )
            return 0
        # qboard checks a code path first, one per git tree; batches of 256 KB keep a huge glob under ARG_MAX
        batches, size = [[]], 0
        for p in (p for p in paths if not p.endswith("/*")):
            if size + len(p) > 1 << 18 and batches[-1]:
                batches.append([])
                size = 0
            batches[-1] += ["--path", p]
            size += len(p) + 8
        for args in filter(None, batches):
            try:
                r = subprocess.run(["qboard", "gate", *args], capture_output=True, text=True)
            except Exception as e:
                r = subprocess.CompletedProcess([], 1, "", repr(e))
            if r.returncode:
                print(
                    f"shell-gate: `qboard gate` failed ({r.stderr.strip()}), so the board cannot check this write.",
                    file=sys.stderr,
                )
                return 2
            if r.stdout:
                print(r.stdout, end="")
                break
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        if os.environ.get("SHELL_GATE_STRICT"):
            raise
        sys.exit(0)
