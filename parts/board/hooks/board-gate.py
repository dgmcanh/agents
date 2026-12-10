#!/usr/bin/env -S uv run --script
"""Board gate: a Bash write of a code, style or markup file under a source tree is refused; an Edit or a Write of a code file in a git tree whose branch names a ticket
needs an open board item holding that id, and one for an item sized M or L needs a `design*` file in its item or block folder (skills/board/SKILL.md)."""

import importlib.util, json, os, re, sqlite3, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "skills", "board", "scripts")]
sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "core", "hooks"))
from _common import CODE  # noqa: E402
import boardq  # noqa: E402

TICKET = re.compile(r"\b([A-Z][A-Z0-9]+-\d+)\b")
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
KEYWORDS = {"if", "while", "until", "then", "do", "else", "elif", "{", "!"}
SHELLS = {"sh", "bash", "zsh", "dash"}
PYTHON = re.compile(r"python[\d.]*")
UV_VALUED = {"--with", "--python", "-p", "--project", "--directory", "--env-file", "--group", "--extra"}
DURATION = re.compile(r"\d+(?:\.\d+)?[smhd]?")
OPEN = ("in progress", "in review")
SOURCE_ROOT = re.compile(r"/(?:source|\.workspace/\.wt|bench)/|/workspace/agents/")
GENERATED = re.compile(r"/(?:node_modules|dist|build|coverage|\.next)/")
STYLE = re.compile(r"\.(css|scss|less|html|vue|svelte)$")
PWD = re.compile(r"\$\{PWD\}|\$PWD\b|\$\(pwd\)|`pwd`")
SUBST = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
# an unset variable: a path holding it stays unknown, never the hook's own environment
UNKNOWN = "$__BOARD_GATE_UNKNOWN__"
# `$PWD` held unresolved through `written`, so a shell string it returns resolves it after its own `cd`
HELD_PWD = "$__BOARD_GATE_PWD__"


def tree_of(path):
    d = os.path.dirname(os.path.abspath(path))
    while d and d != os.path.dirname(d):
        if os.path.exists(os.path.join(d, ".git")):
            return d
        d = os.path.dirname(d)
    return None


def board_of(path):
    d = os.path.abspath(path)
    while d and d != os.path.dirname(d):
        b = os.path.join(d, ".workspace", "board")
        if os.path.isdir(b):
            return b
        d = os.path.dirname(d)
    return None


def open_items(board, key):
    """The open items whose id or jira is the key; None for a board with no database, which gates nothing."""
    db = os.path.join(board, "board.db")
    if not os.path.exists(db):
        return None
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
    conn.row_factory = sqlite3.Row
    return [it for it in boardq.items(conn) if key in (it["id"], it["jira"]) and it["status"] in OPEN]


def has_design(board, it):
    """A non-empty `design*` file, or a `design*` folder holding one, in the item's folder or its block's."""
    item = os.path.join(board, "artifacts", *it["path"].split("/"))
    for d in {item, os.path.dirname(item) if it["block"] else item}:
        for name in os.listdir(d) if os.path.isdir(d) else []:
            p = os.path.join(d, name)
            if not name.lower().startswith("design"):
                continue
            if (
                os.path.isfile(p)
                and os.path.getsize(p)
                or os.path.isdir(p)
                and any(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(p) for f in fs)
            ):
                return True
    return False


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
    """The code paths a Bash call names when it writes a code file, resolved against its cwd."""
    spec = importlib.util.spec_from_file_location("dod_gate", os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "done-gate", "hooks", "dod-gate.py"))
    dod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dod)
    out = set()
    # a shell fed the command drops each NUL and runs the rest
    command = dod.expand_vars(PWD.sub("${PWD}", (data.get("tool_input", {}).get("command") or "").replace("\0", "")))
    walk(dod, command, data.get("cwd") or os.getcwd(), out)
    return sorted(p for p in out if not dod.SCRATCH.search(os.path.realpath(p)))


def walk(dod, command, here, out, depth=0, bodies=None):
    """Adds the code paths a command writes to out, statement by statement, following each `cd` from folder here.
    A substitution walked inside it shares bodies, since its text holds the tags of heredocs held by the outer walk."""
    bodies = [] if bodies is None else bodies

    def hold(m):
        """Holds a heredoc's body aside and leaves a tag after its `<<WORD`, keeping the rest of the opener line in the walk."""
        opener = m.group(0)[: m.start(2) - m.start() - 1]
        cut = re.match(r"<<-?\s*['\"]?\w+['\"]?", opener).end()
        bodies.append(m.group(0)[len(opener) :])
        # shell_paths drops every NUL from the command, so no command can type a tag
        return f"{opener[:cut]}\0{len(bodies) - 1}\0{opener[cut:]}"

    text, safe = uncommented(re.sub(r"\\\n", " ", dod.HEREDOC.sub(hold, command)))
    # a backtick body is walked whole as a substitution, so its operators do not split this line
    safe = re.sub(r"`[^`]*`", lambda m: re.sub(r"[;&|()\n]", "_", m.group(0)), safe)
    stack, start, orelse, prev = [], 0, False, ""
    for i, c in enumerate(safe + ";"):
        # `2>&1`, `&>` and `>|` keep their `&` and `|`
        near = safe[i - 1 : i] + (safe[i + 1 : i + 2] if c == "&" else "")
        if c not in ";&|\n()" or c in "&|" and ">" in near:
            continue
        # a `cd` before a lone `&` or `|` runs in its own process; one after `cd … ||` runs only when that cd failed
        lone = c in "&|" and c not in safe[i - 1 : i] + safe[i + 1 : i + 2]
        part = text[start:i]
        moved, start = statement(dod, part, here, out, bodies, depth), i + 1
        here = here if lone or orelse else moved
        prev = part if part.strip() else prev
        orelse = c == "|" and safe[i - 1 : i] == "|" and is_cd(dod, prev)
        if c == "(":
            stack.append(here)
        elif c == ")" and stack:
            here = stack.pop()


def command_words(dod, part):
    """The words of one statement from its command on, its keywords and wrappers dropped."""
    words = [w for w in dod.shell_words(part) or [] if w not in KEYWORDS]
    while words and words[0] in WRAPPERS | {"builtin"}:
        words = words[1:]
    return words


def is_cd(dod, part):
    """True when the statement is a `cd` or `pushd` whose success skips a following `||`; a `!` flips that."""
    raw = [w for w in dod.shell_words(part) or [] if w not in KEYWORDS - {"!"}]
    return raw[:1] != ["!"] and command_words(dod, part)[:1] in (["cd"], ["pushd"])


def statement(dod, part, here, out, bodies, depth):
    """Adds the code paths one statement writes to out, resolved in folder here; returns the folder after it, None when unknown."""
    words = command_words(dod, part)
    if words[:1] == ["popd"]:
        return None
    if words[:1] in (["cd"], ["pushd"]):
        args = [w for w in words[1:] if w == "-" or not w.startswith("-")]
        to = os.path.expanduser(os.path.expandvars(PWD.sub(lambda _: here or UNKNOWN, args[0] if args else "~")))
        if to == "-" or "$" in to or here is None and not os.path.isabs(to):
            return None
        # `cd -P` resolves symlinks as the kernel does; a plain `cd` drops a `..` by name
        modes = [c for w in words[1:] if w.startswith("-") and w not in ("-", "--") for c in w if c in "LP"]
        return (os.path.realpath if modes[-1:] == ["P"] else os.path.normpath)(os.path.join(here or "/", to))
    # single-quoted text is not substituted, but a quoted heredoc tag must reach the substitution's own walk
    unquoted = re.sub(r"(<<-?\s*'[^'\n]*')|'[^']*'", lambda m: m.group(1) or "''", part)
    for body in [a or b for a, b in SUBST.findall(unquoted)] if depth < 3 else []:
        walk(dod, body, here, out, depth + 1, bodies)
    now = here or UNKNOWN
    tags = [
        PWD.sub(HELD_PWD, bodies[int(n)]) if quote else held_pwd(bodies[int(n)], now, quotes=False)
        # a heredoc inside a substitution belongs to the substitution's own walk
        for quote, n in re.findall(r"<<-?\s*(['\"]?)[\w.-]+['\"]?\0(\d+)\0", SUBST.sub(UNKNOWN, part))
    ]
    line = SUBST.sub(UNKNOWN, re.sub(r"\0\d+\0", "", held_pwd(part, now))) + "".join(tags)
    found, inner = written(dod, line)
    for body in inner if depth < 3 else []:
        walk(dod, body.replace(HELD_PWD, "${PWD}"), here, out, depth + 1, bodies)
    for t in (t for t in found if t):
        p = os.path.expanduser(os.path.expandvars(t.strip("()`").replace(HELD_PWD, here or UNKNOWN)))
        # a variable still unset here gets its value only at run time
        if (dod.CODE.search(p) or STYLE.search(p)) and "$" not in p and "\0" not in p and (here or os.path.isabs(p)):
            # no normpath: the kernel resolves a `..` after a symlink physically, and main's realpath does the same
            out.add(os.path.join(here or "/", p))
    return here


def written(dod, command):
    """The files a command line writes (redirect and `tee` targets, `sed -i` operands, Python writes), and the shell scripts it runs:
    `sh -c` strings and shell heredocs, which the caller walks for their own `cd`."""
    live = os.path.expandvars(dod.expand_vars(dod.HEREDOC.sub(lambda m: m.group(0).split("\n", 1)[0], command)))
    found, inner = redirects(dod, live)
    found += list(dod.sed_files(live))
    docs = [(m.group(2), line_of(command, m)) for m in dod.HEREDOC.finditer(command)]
    scripts = [body for body, at in docs if doc_runner(dod, at) == "py"]
    inner += [body for body, at in docs if doc_runner(dod, at) == "sh"]
    for src in scripts + dod.python_c_scripts(live):
        targets = dod.py_targets(src)
        found += [t for t in targets if t] if targets is not None else [a or b for a, b in dod.WRITE_CALL.findall(src)]
    return found, inner


def redirects(dod, line):
    """The targets of each `>` operator and `tee` operand, and the strings `sh -c` runs; a quoted `>` is text."""
    text, safe = uncommented(line)
    words, safe = dod.shell_words(text), dod.shell_words(safe)
    if words is None or safe is None or len(words) != len(safe):
        return [a or b for a, b in dod.TARGETS.findall(text)], []
    out, inner, start, wrapped, valued = [], [], True, False, False
    for i, w in enumerate(words):
        op = dod.is_op(safe[i])
        nxt = words[i + 1] if i + 1 < len(words) else ""
        name = w.rsplit("/", 1)[-1]
        if op and ">" in w and not w.endswith("&") and not dod.is_op(nxt):
            out.append(nxt)
        elif start and name == "tee":
            out += [t for t in words[i + 1 :][: next_op(dod, words[i + 1 :])] if not t.startswith("-")]
        elif dod.shell_c(words, i) and nxt:
            inner.append(nxt)
        # a wrapper with its options and duration, or an assignment, leaves the next word in command position
        keep = False
        if start and not op:
            if valued:
                keep, valued = True, False
            elif w in KEYWORDS and not wrapped:
                keep = True
            elif name in WRAPPERS or ASSIGN_WORD.match(w):
                keep, wrapped = True, wrapped or name in WRAPPERS
            elif wrapped and w.startswith("-"):
                keep, valued = True, w in WRAPPER_VALUED
            elif wrapped and DURATION.fullmatch(w):
                keep = True
        start = (op and w not in (">", ">>", ">|", "&>", "<")) or keep
        wrapped = wrapped and not op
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
    """The line without its comments, and a copy with each operator character inside quotes made `_`,
    since shlex drops the quotes that made it text and reads a comment as words."""
    text, safe, quote, i, boundary = [], [], None, 0, True
    while i < len(line):
        c = line[i]
        if c == "\\" and quote != "'" and i + 1 < len(line):
            text.append(line[i : i + 2])
            safe.append(c + ("_" if line[i + 1] in "<>|;&()" else line[i + 1]))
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
        safe.append("_" if quote and c in "<>|;&()\n" else c)
        boundary = quote is None and c in " \t\n;&|()"
        i += 1
    return "".join(text), "".join(safe)


def doc_runner(dod, at):
    """`sh` or `py` when the command a heredoc feeds is a shell or a Python that reads its script from stdin."""
    words = dod.shell_words(at) or []
    rest = words[max((i for i, w in enumerate(words) if dod.is_op(w)), default=-1) + 1 :]
    while rest and (rest[0] in KEYWORDS or ASSIGN_WORD.match(rest[0])):
        rest = rest[1:]
    if rest[:2] == ["uv", "run"]:
        rest = rest[2:]
        while rest and rest[0].startswith("-"):
            rest = rest[2:] if rest[0] in UV_VALUED else rest[1:]
    while rest and rest[0].rsplit("/", 1)[-1] in WRAPPERS:
        rest = rest[1:]
        while rest and (rest[0].startswith("-") or DURATION.fullmatch(rest[0]) or ASSIGN_WORD.match(rest[0])):
            rest = rest[2:] if rest[0] in WRAPPER_VALUED else rest[1:]
    if not rest or not all(a.startswith("-") for a in rest[1:]):
        return None
    name = rest[0].rsplit("/", 1)[-1]
    return "sh" if name in SHELLS else "py" if PYTHON.fullmatch(name) else None


def next_op(dod, words):
    return next((k for k, w in enumerate(words) if dod.is_op(w)), len(words))


def line_of(command, m):
    return command[command.rfind("\n", 0, m.start()) + 1 : m.start()]


def main():
    data = json.load(sys.stdin)
    tool = data.get("tool_name")
    if data.get("hook_event_name") != "PreToolUse":
        return 0
    if tool == "Bash":
        paths = shell_paths(data)
        real = [os.path.realpath(p) for p in paths]
        source = [p for p in real if SOURCE_ROOT.search(p) and not GENERATED.search(p)]
        if source:
            deny(
                "Source files change only through the Edit and Write tools, never a shell write (the user's ruling of "
                f"2026-12-06): {', '.join(source)}. Nothing ran; make the change with Edit or Write."
            )
            return 0
        for path in paths:
            if check(path):
                break
    elif tool in ("Edit", "MultiEdit", "Write"):
        check(data.get("tool_input", {}).get("file_path") or "")
    return 0


def check(path):
    """Prints a refusal and returns True when the gate refuses an edit of path."""
    tree = tree_of(path)
    board = board_of(os.environ.get("CLAUDE_PROJECT_DIR") or path)
    if not tree or not board or tree.startswith(os.path.dirname(board)) and "/.wt/" not in tree + "/":
        return False
    branch = subprocess.run(
        ["git", "-C", tree, "branch", "--show-current"], capture_output=True, text=True
    ).stdout.strip()
    m = TICKET.search(branch)
    if not m or m.group(1).endswith("-0"):
        return False
    key = m.group(1)
    items = open_items(board, key)
    if items is None:
        return False
    if not items:
        deny(
            f"No board item holds {key} at in progress or in review, and this tree's branch is `{branch}`. Register the work first: "
            f"`uv run .claude/parts/board/skills/board/scripts/board.py add <topic> {key} --title … --jira {key} --status in-progress` "
            f"(the `board` skill; for an epic key the block is `epic`, never the key), or, when an item already holds the work, "
            f"set its key with `board.py rename <id> <id> --jira {key}`; then repeat this edit."
        )
        return True
    sized = [it for it in items if it["size"] in ("M", "L") and it["status"] == "in progress"]
    if CODE.search(path) and sized and not any(has_design(board, it) for it in sized):
        it = sized[0]
        note = f".workspace/board/artifacts/{it['path']}/design-note.md"
        deny(
            f"{it['id']} is size {it['size']}, so its design note comes before the build (definition-of-done.md): write "
            f"`{note}`, naming every hop a new header, status or field crosses, then repeat this edit. "
            f"A size set too high is fixed with `board.py mv {it['id']} in-progress --size S`."
        )
        return True
    return False


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        if os.environ.get("BOARD_GATE_STRICT"):
            raise
        sys.exit(0)
