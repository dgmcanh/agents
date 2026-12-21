#!/usr/bin/env -S uv run --script
"""Definition of Done gate: a first push, a pull request create, ready or body edit is refused once with its section's items;
a status cell is checked; a done claim after a code edit with no check run is sent back once per cooldown;
a source-repo commit before manual-test, and a test-file write before test-design, are refused once;
a closing ask a rule already settles is sent back once."""

import ast, glob, hashlib, json, os, re, shlex, sys, tempfile, time, tomllib, warnings
from datetime import datetime

sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "hook-kit", "hooks"))
from _common import heredocs, unheredoc  # noqa: E402

DOC_PATH = ".claude/parts/done-gate/docs/definition-of-done.md"
DOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "definition-of-done.md")
WINDOW_S = 20 * 60
STOP_COOLDOWN_S = 30 * 60
DAY_S = 24 * 3600
LEAVES = "Anything that leaves the machine"
AT = r"(?:^|[;&|(`]\s*|\$\(\s*)"
PUSH = re.compile(AT + r"(?:\w+=\S+\s+)*git\s+(?:-C\s+\S+\s+)?push\b", re.M)
PR = re.compile(AT + r"(?:\w+=\S+\s+)*gh\s+pr\s+(?:create|ready)\b", re.M)
COMMIT = re.compile(
    AT + r"(?:\w+=\S+\s+)*(?:git\s+(?:(?:-C\s+(\S+)|-c\s+\S+)\s+)*commit\b"
    r"|(?:(?:env|timeout\s+\S+)\s+(?:\w+=\S+\s+)*)?(?:[^\s;&|(`]*/)?(?:uv|python[\d.]*)\s"
    r"[^;&|\n(`]*?commit-own\.py[\"']?())",
    re.M,
)
CD = re.compile(r"(?:^|[;&|(]\s*)cd\s+(\S+)")
CODE_REPO = re.compile(r"/(?:source|\.workspace/\.wt)/")
TEST_FILE = re.compile(
    r"[.-](?:spec|test)\.[cm]?[jt]sx?$|(?:^|/)test_[\w-]+\.(?:py|sh)$|_test\.(?:py|go)$|(?:^|/)tests/[\w/-]+\.rs$"
)
UNDESIGNED = (
    "Rule `Write the test first, its cases chosen with the test-design skill`: this is a test file, and this session "
    "has not loaded the `test-design` skill. Nothing was written. Load it and check the case against it: a change "
    "with no behaviour change, such as a log line, a refactor or a renamed internal, takes no new case. Then repeat "
    "the same call unchanged if the case still stands. An edit that adds no case: repeat the same call unchanged."
)
UNTESTED = (
    "Definition of Done, before a commit in a source repo: a manual run of the change comes before its commit, "
    "and this session has not loaded the `manual-test` skill. Nothing in this call ran, the steps chained before it "
    "included. Load it, run the change by it, then repeat the same call "
    "unchanged. A commit that holds no code change: repeat the same call unchanged."
)
SELF_REVIEW = ".workspace/self-review/checklist.md"
SELF_REVIEW_DUE = "Definition of Done, self-review: this session edited code after its last self-review steps. "
SCRIPTS = "`uv run .claude/parts/done-gate/scripts/"
SELF_REVIEW_STEPS = {
    "walk": f"the walk of {SELF_REVIEW}: read it, take one row at a time, ask its question, run the script it names "
    "and fix what it finds",
    "callers": f"the caller search: {SCRIPTS}diff-callers.py` in each repo the change touches, every caller it lists read",
    "port": f'the run of the shell port against its original: {SCRIPTS}port-diff.py --old "<old cmd>" --new "<new cmd>" '
    "--cases <file>`, each difference fixed or named",
}
CODE = re.compile(r"\.(ts|tsx|js|jsx|mjs|cjs|py|go|java|rb|rs|c|h|cc|cpp|cs|php|sh|zsh|sql|tf|kt|swift)$")
STATUS = re.compile(r"^(pass|verified|built|fixed|done)\b", re.I)
PATHLIKE = re.compile(r"[\w./-]+\.\w+")
# scratch and temp files are not the product
SCRATCH = re.compile(r"(?:^|/)(?:scratchpad|tmp|private/tmp|\.workspace/board)/")
# what a shell edit writes: a redirect or tee names its target; sed -i writes the operands after its script
TARGETS = re.compile(r"(?:^|[^\d&>])>>?\s*[\"']?([^\s;&|\"']+)|\btee\s+(?:-a\s+)?[\"']?([^\s;&|\"']+)")
SED_EDIT = re.compile(r"\bsed\s(?:[^;&|\n]*\s)?(?:-\w*[iI]|--in-place)")
SHELL_OPS = set("();<>|&")
CONTROL_OPS = {";", "&&", "||", "|", "|&", "&", "(", ")", ";;", "{", "}"}
GH_EDITS = ("--body", "--body-file", "--title", "-b", "-F", "-t")
# words that run the next word as the command; timeout also takes its duration
WRAPPERS = set("if then else elif do while until ! { time sudo nohup command exec env".split())
ASSIGN = re.compile(r"(?:^|[\s;&|(])(\w+)=(\"[^\"$`]*\"|'[^']*'|[^\s;&|\"'`()]+)(?=[\s;&|)]|$)")
VAR = re.compile(r"\$(?:\{(\w+)\}|(\w+))")
SHELLS = ("sh", "bash", "zsh", "dash", "ksh")
WORD = re.compile(r"[^\s'\"`;&|()<>]+")
STDIN_SCRIPT = re.compile(r"\bpython[\d.]*\s+-(?:\s|$)")
# a write call in a stdin script, with its literal path when it has one
WRITE_CALL = re.compile(
    r"\bopen\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"][wa]|Path\(\s*['\"]([^'\"]+)['\"]\s*\)\.write_(?:text|bytes)\(|\.write_(?:text|bytes)\(|\bos\.(?:replace|rename)\(|\bshutil\.(?:copy|move)"
)
# the Python calls that build a path, and the ones that write their second argument
PATH_CALLS = {
    "Path",
    "PurePath",
    "PosixPath",
    "join",
    "joinpath",
    "with_name",
    "with_suffix",
    "resolve",
    "absolute",
    "expanduser",
}
MOVES = {
    ("os", "replace"),
    ("os", "rename"),
    ("shutil", "copy"),
    ("shutil", "copy2"),
    ("shutil", "copyfile"),
    ("shutil", "move"),
}
CHECK = re.compile(
    r"\b(vitest|jest|mocha|pytest|go\s+test|bun\s+(?:test|run\s+(?:test|lint|typecheck|check|gate|build))|bunx\s+(?:tsc|eslint|vitest|prettier|playwright)|npm\s+(?:test|run\s+(?:test|lint|typecheck|check|build))|pnpm\s+(?:test|lint|typecheck|check|run\s+(?:test|lint|typecheck|check|build))|yarn\s+(?:test|lint)|npx\s+(?:tsc|eslint|vitest|jest|prettier|playwright)|tsc\b|eslint\b|prettier\s+--check|ruff|mypy|rspec|phpunit|mvn\s+(?:test|verify)|gradle\s+test|als\s+(?:e2e|int-tests|admin-e2e)|terraform\s+(?:validate|plan))|--self-test\b|(?:\b(?:sh|bash)\s+|(?<![\w.])\./)[\w./$-]*(?:test[_-][\w-]+\.sh|tests/[\w/-]*run\.sh)|\bpython[\d.]*\s+(?:-\S+\s+)*-m\s+unittest(?![\w.])|\b(?:uv\s+run|python[\d.]*)\s+(?:(?:--with|--python|--project|--directory|-W|-X)\s+\S+\s+|-\S+\s+)*(?:[^\s;&|]*/)?test_[\w-]+\.py(?![\w.-])"
)


def declared_checks():
    """The check commands each part in the parts store declares in its build.toml; a broken one is skipped."""
    out = []
    for f in sorted(glob.glob(os.path.expanduser("~/.handbook/parts/*/build.toml"))):
        try:
            with open(f, "rb") as fh:
                out += [re.compile(rf"\b(?:{c})") for c in tomllib.load(fh).get("checks", [])]
        except OSError, ValueError, TypeError, re.error:
            continue
    return out


DECLARED = declared_checks()
# a closing skipped/risk line names what was not done, so it carries no done claim
TRAILER = re.compile(r"\s*\**\s*(skipped|risks?|not checked|unchecked)\b", re.I)
CLAIM = re.compile(
    r"\b(done|finished|completed?|fixed|verified|implemented|shipped|ready (?:for|to)|all (?:pass|green)|passes)\b",
    re.I,
)


def state_path(session):
    folder = os.path.join(tempfile.gettempdir(), "claude-dod-gate")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, re.sub(r"[^\w-]", "_", session or "none") + ".json")


def state(session):
    """Each once-key of the session with the time it was last refused."""
    try:
        return json.load(open(state_path(session)))
    except OSError, ValueError:
        return {}


def once(session, key, window=WINDOW_S):
    """True the first time a key is seen in a session within the window."""
    path = state_path(session)
    seen = state(session)
    now = time.time()
    seen = {k: t for k, t in seen.items() if now - t < max(window, DAY_S)}
    first = key not in seen or now - seen[key] >= window
    if first:
        seen[key] = now
    json.dump(seen, open(path, "w"))
    return first


def row_time(d):
    """A transcript row's time in epoch seconds; a row without one counts as new."""
    try:
        return datetime.fromisoformat(d["timestamp"]).timestamp()
    except KeyError, TypeError, ValueError:
        return float("inf")


def shown(data, text, since=0.0):
    """Whether a refusal reached the model after `since`: a sibling hook's block on the same call can hide its reason."""
    try:
        f = open(data.get("transcript_path") or "", errors="replace")
    except OSError:
        return True
    head = text[:60]
    with f:
        for line in f:
            if head not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict) or row_time(d) < since:
                continue
            content = (d.get("message") or {}).get("content")
            for b in content if isinstance(content, list) else []:
                c = b.get("content") if isinstance(b, dict) and b.get("type") == "tool_result" else ""
                c = c if isinstance(c, str) else "".join(x.get("text", "") for x in c or [] if isinstance(x, dict))
                if c.startswith("PreToolUse:") and head in c:
                    return True
    return False


def due(data, keys, text, window=WINDOW_S):
    """A once-only refusal is due when first met, and again until its text reaches the model after that refusal."""
    session, keys = data.get("session_id"), [keys] if isinstance(keys, str) else keys
    fresh = [once(session, k, window) for k in keys]
    # a subagent's hook errors may land in a transcript this payload does not name, so it keeps the plain once
    if any(fresh) or data.get("agent_id"):
        return any(fresh)
    seen = state(session)
    return not shown(data, text, max(seen.get(k, 0.0) for k in keys))


def items(title):
    """The bullet items of one section of the Definition of Done; none when the doc cannot be read."""
    try:
        section = open(DOC).read().split(f"\n## {title}\n", 1)[1].split("\n## ", 1)[0]
    except OSError, IndexError:
        return []
    return [line for line in section.splitlines() if line.startswith("- ")]


def own_repo(rest):
    """The repo `scripts/commit-own.py` would commit in, read as its argparse does; None for no commit."""
    lex = shlex.shlex(rest, posix=True, punctuation_chars="();<>|&\n")
    lex.whitespace, lex.whitespace_split, lex.commenters = " \t\r", True, ""
    skip = False
    try:
        for word in lex:
            if skip:
                skip = False
            elif re.fullmatch(r"[;&|()\n]+", word) or word in ("-h", "--help"):
                return None
            elif word.startswith(("<", ">")) or re.fullmatch(r"-m|--m[a-z]*", word):
                skip = True
            elif word.isdigit() and (ahead := lex.get_token() or "").startswith(("<", ">")):
                lex.push_token(ahead)
            elif not word.startswith("-"):
                return word
    except ValueError:
        pass
    return None


def commit_untested(data, live):
    """A commit in a source repo or a worktree from a session whose transcript never loaded manual-test."""
    live = re.sub(r"\\\n", " ", expand_vars(live))
    at = data.get("cwd") or ""
    hit, last = False, 0
    for m in COMMIT.finditer(live):
        for cd in CD.findall(live[last : m.start()]):
            at = os.path.join(at, os.path.expanduser(cd.strip("'\"")))
        last = m.start()
        repo = m.group(1) or "" if m.group(2) is None else own_repo(live[m.end() : m.end() + 4096])
        if repo is not None:
            where = os.path.join(at, os.path.expanduser(repo.strip("'\"")))
            hit = hit or bool(CODE_REPO.search(os.path.abspath(where) + "/"))
    if not hit:
        return False
    return not loaded(data, "manual-test")


def loaded(data, skill):
    """A Skill call or the user's slash command loaded the skill; an unreadable transcript counts as loaded."""
    try:
        f = open(data.get("transcript_path") or "", errors="replace")
    except OSError:
        return True
    typed = f"<command-name>/{skill}</command-name>"
    with f:
        for line in f:
            if skill not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            content = (d.get("message") or {}).get("content")
            if d.get("type") == "user" and isinstance(content, str) and typed in content:
                return True
            if d.get("type") == "assistant" and isinstance(content, list):
                for b in content:
                    if (
                        isinstance(b, dict)
                        and b.get("name") == "Skill"
                        and (b.get("input") or {}).get("skill") == skill
                    ):
                        return True
    return False


def refuse_once(data, keys, title, what):
    head = (
        f"Definition of Done, before {what}: nothing in this call ran, the steps chained before it included. "
        f"Meet each item of `## {title}` in {DOC_PATH}, then repeat the same call unchanged."
    )
    if not due(data, [hashlib.sha1(k.encode()).hexdigest() for k in keys], head):
        return 0
    print("\n".join([head] + items(title)), file=sys.stderr)
    return 2


def cells(line):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def status_rows(text):
    """Table rows whose cells set a done status, with the cells."""
    for line in text.splitlines():
        if line.lstrip().startswith("|") and not re.match(r"^\s*\|\s*-", line):
            c = cells(line)
            if any(STATUS.match(x) for x in c[1:]):
                yield line, c


def check_rows(new_text, old_text=""):
    old = set(old_text.splitlines())
    problems, kinds = [], set()
    for line, c in status_rows(new_text):
        if line in old:
            continue
        if len(c) >= 6 and STATUS.match(c[4] or "") and c[4].lower().startswith("pass"):
            kinds.add("A test result or a defect")
            if not c[5]:
                problems.append(f"`{c[0]}` is set to pass with no evidence in its Evidence cell")
        elif any(x.lower() == "verified" for x in c) and re.match(r"^(D|DW|BUG|[A-Z]+-)\S*\d", c[0] or ""):
            kinds.add("A test result or a defect")
            if not c[-1]:
                problems.append(f"`{c[0]}` is set to verified with an empty last cell; name the fix and the re-run")
        else:
            kinds.add("A code change")
    return problems, kinds


def session_calls(path):
    """Every tool call in the transcript's last 4 MB, oldest first."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 4_000_000))
            lines = f.read().decode("utf-8", "replace").split("\n")
    except OSError:
        return []
    calls = []
    for line in lines:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") == "assistant":
            for b in d.get("message", {}).get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    calls.append((b.get("name"), b.get("input") or {}))
    return calls


def self_review_due(data):
    """The self-review steps the session has not run since its last code edit, where the workspace keeps a checklist."""
    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ""
    if not os.path.isfile(os.path.join(root, SELF_REVIEW)):
        return []
    calls = [
        (n, str(ti.get("command", "")), str(ti.get("file_path", "")))
        for n, ti in session_calls(data.get("transcript_path", ""))
    ]
    shell_read = {stem(p) for n, cmd, p in calls if n == "Read" and p.endswith(".sh")} | {
        stem(p) for n, cmd, _ in calls if n == "Bash" and SHELL_READ.search(cmd) for p in SH_PATH.findall(cmd)
    }
    missing, port = set(), False
    for name, cmd, path in calls:
        if SELF_REVIEW in path or (name == "Bash" and reads_checklist(cmd)):
            missing.discard("walk")
        elif name == "Bash" and runs(cmd, "diff-callers.py"):
            missing.discard("callers")
        elif name == "Bash" and runs(cmd, "port-diff.py"):
            missing.discard("port")
        elif (name in ("Edit", "MultiEdit", "Write") and product(path)) or (name == "Bash" and shell_edits_code(cmd)):
            port = port or (path.endswith(".py") and stem(path) in shell_read)
            missing |= {"walk", "callers"} | ({"port"} if port else set())
    return [k for k in SELF_REVIEW_STEPS if k in missing]


SHELL_READ = re.compile(r"(?:^|[;&|]\s*|\bcd \S+ && )(?:cat|head|tail|less|bat|sed|git show)\b")
READ_VERB = re.compile(r"\s*(?:cat|head|tail|less|bat|sed|git show)\b")


def reads_checklist(cmd):
    """One command of the line reads the checklist: it starts with a read verb, names the file, and writes nothing."""
    return any(
        READ_VERB.match(seg) and SELF_REVIEW in seg and ">" not in seg and not SED_EDIT.search(seg)
        for seg in re.split(r"[;&|\n]", cmd)
    )


SH_PATH = re.compile(r"[\w./~$\"-]+\.sh\b")


def stem(path):
    return os.path.basename(path).rsplit(".", 1)[0].replace("-", "_").strip('"')


def runs(cmd, script):
    """The command runs the script, by uv, python or its own path, rather than only naming it."""
    s = re.escape(script)
    return bool(re.search(rf"(?:\buv run\b|\bpython[\d.]*\b)[^;&|]*?{s}|(?:^|[;&|(]\s*)[^\s;&|]*{s}", cmd))


def refuse_self_review(data, kind):
    try:
        missing = self_review_due(data)
    except Exception:
        return 0  # a broken check never switches off the push and PR refusal after it
    text = SELF_REVIEW_DUE + "Nothing in this call ran. Missing: " + "; ".join(SELF_REVIEW_STEPS[k] for k in missing)
    if not missing or not due(data, "self-review:" + kind, text):
        return 0
    print(text + ". Then repeat the same call unchanged.", file=sys.stderr)
    return 2


def pre(data):
    tool = data.get("tool_name", "")
    ti = data.get("tool_input", {}) or {}
    if tool == "Agent":
        kind = ti.get("subagent_type")
        return refuse_self_review(data, kind) if kind in ("reviewer", "tester") else 0
    if tool == "Bash":
        command = ti.get("command", "") or ""
        live = unheredoc(command)
        if commit_untested(data, live) and due(data, "commit:manual-test", UNTESTED, DAY_S):
            print(UNTESTED, file=sys.stderr)
            return 2
        found = gated(live)
        if found is None:
            found = [("pr", command)] if PR.search(live) else [("push", command)] if PUSH.search(live) else []
        if not found:
            return 0
        pr = any(k == "pr" for k, _ in found)
        if refuse_self_review(data, "pr" if pr else "push"):
            return 2
        # a target with no repo or branch of its own is told apart by where it runs
        keys = [f"{k}:{t}" + (f"@{data.get('cwd', '')}" if "@" in t else "") for k, t in found]
        return refuse_once(data, keys, LEAVES, "this pull request" if pr else "this push")
    path = str(ti.get("file_path", ""))
    if tool in ("Edit", "MultiEdit", "Write") and TEST_FILE.search(path) and not SCRATCH.search(path):
        if (
            not data.get("agent_id")
            and not loaded(data, "test-design")
            and due(data, "write:test-design", UNDESIGNED, DAY_S)
        ):
            print(UNDESIGNED, file=sys.stderr)
            return 2
    if tool in ("Edit", "MultiEdit", "Write") and str(ti.get("file_path", "")).endswith(".md"):
        if tool == "Write":
            new, old = ti.get("content", "") or "", ""
        elif tool == "Edit":
            new, old = ti.get("new_string", "") or "", ti.get("old_string", "") or ""
        else:
            edits = ti.get("edits", []) or []
            new = "\n".join(e.get("new_string", "") for e in edits)
            old = "\n".join(e.get("old_string", "") for e in edits)
        problems, kinds = check_rows(new, old)
        if problems:
            print("Definition of Done: " + "; ".join(problems) + f". Source: {DOC_PATH}", file=sys.stderr)
            return 2
        kinds = {k for k in kinds if once(data.get("session_id"), "status:" + k)}
        if kinds:
            titles = ", ".join(f"`## {k}`" for k in sorted(kinds))
            out = {
                "hookEventName": "PreToolUse",
                "additionalContext": f"The status you are setting is done per {titles} in {DOC_PATH}.",
            }
            print(json.dumps({"hookSpecificOutput": out}))
    return 0


def starts_turn(row):
    """A human prompt, a notification or a peer message; a row of tool results or an injected meta row does not."""
    if row.get("type") != "user" or row.get("isMeta"):
        return False
    c = row.get("message", {}).get("content")
    if isinstance(c, str):
        return True
    return any(isinstance(b, dict) and b.get("type") == "text" for b in c or [])


def last_turn(path):
    """The tool calls and the final text of the assistant since the row that started this turn."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 4_000_000))
            lines = f.read().decode("utf-8", "replace").split("\n")
    except OSError:
        return [], ""
    calls, text = [], ""
    for line in reversed(lines):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if starts_turn(d):
            break
        if d.get("type") == "assistant":
            for b in d.get("message", {}).get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    calls.append((b.get("name"), b.get("input") or {}))
                elif isinstance(b, dict) and b.get("type") == "text" and not text:
                    text = b.get("text", "")
    return calls, text


def product(path):
    return bool(CODE.search(path)) and not SCRATCH.search(path)


def is_op(word):
    return word != "" and set(word) <= SHELL_OPS


def shell_words(text):
    """The shlex words of a command line, or None when it does not lex even with its inline comments cut."""
    for t in (text, re.sub(r"\s#[^\n]*", " ", text)):
        lex = shlex.shlex(t.replace("\n", " ; "), posix=True, punctuation_chars=True)
        lex.whitespace_split, lex.commenters = True, ""
        try:
            return list(lex)
        except ValueError:
            pass
    return None


def flag_value(args, *names):
    """The value of the first of the named options, as `--x v` or `--x=v`; empty when absent."""
    for i, a in enumerate(args):
        if a in names and i + 1 < len(args):
            return args[i + 1]
        if "=" in a and a.split("=", 1)[0] in names:
            return a.split("=", 1)[1]
    return ""


def quoted_substitutions(command):
    """The text of each $( ) or backtick inside double quotes, which shlex keeps inside one word."""
    out, i, q = [], 0, None
    while i < len(command):
        c = command[i]
        if c == "\\" and q != "'":
            i += 2
            continue
        if c in "'\"" and q in (None, c):
            q = None if q else c
        elif q == '"' and (command.startswith("$(", i) or c == "`"):
            start = end = i + (2 if c == "$" else 1)
            if c == "`":
                end = command.find("`", start)
            else:
                depth = 1
                while end < len(command) and depth:
                    depth += {"(": 1, ")": -1}.get(command[end], 0)
                    end += 1
                end = end - 1 if not depth else -1
            if end < 0:
                break
            out.append(command[start:end])
            i = end
        i += 1
    return out


def gated(command):
    """The calls on a command line the gate stops, as (kind, target): a push that sets an upstream, and gh pr create,
    ready or a body or title edit; only words in a command position count. None when the line does not lex."""
    command = re.sub(r"\\\n", " ", command)
    words = shell_words(command.replace("`", " ; "))
    if words is None:
        return None
    out, i, here = [], 0, ""
    for inner in quoted_substitutions(command):
        found = gated(inner)
        out += (
            found
            if found is not None
            else [("pr", inner)]
            if PR.search(inner)
            else [("push", inner)]
            if PUSH.search(inner)
            else []
        )
    while i < len(words):
        if i and not is_op(words[i - 1]):
            i += 1
            continue
        j = i
        while j < len(words):
            w = words[j]
            if re.fullmatch(r"\w+=.*", w) or w in WRAPPERS:
                j += 1
            elif w == "timeout":
                j += 1
                while j < len(words) and words[j].startswith("-"):
                    j += 2 if words[j] in ("-s", "-k", "--signal", "--kill-after") else 1
                j += 1
            elif w.startswith("-") and j > i and words[j - 1] in ("env", "sudo", "nohup", "time", "command", "exec"):
                j += 1
            else:
                break
        if j < len(words) and is_op(words[j]):
            i = j + 1
            continue
        k = j + 1
        while k < len(words) and not is_op(words[k]):
            k += 1
        name, args, i = (words[j].rsplit("/", 1)[-1] if j < len(words) else ""), words[j + 1 : k], max(k, i + 1)
        # the fd of a redirect such as 2>&1 lexes as its own word
        if args and args[-1].isdigit() and k < len(words) and words[k][0] in "<>":
            args = args[:-1]
        if name == "cd" and args:
            here = args[0]
        if "--help" in args or "-h" in args:
            continue
        if name == "git":
            g = 0
            while g < len(args) and args[g].startswith("-"):
                g += 2 if args[g] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace") else 1
            rest = args[g + 1 :] if g < len(args) and args[g] == "push" else None
            if rest is None or any(a in ("--delete", "-d") or a.startswith(":") for a in rest):
                continue
            if any(a == "--set-upstream" or re.fullmatch(r"-[a-zA-Z]*u[a-zA-Z]*", a) for a in rest):
                branch = ([a for a in rest if not a.startswith("-")] or [""])[-1]
                out.append(("push", branch if branch not in ("", "HEAD") else f"{branch}@{here}"))
        elif name == "gh" and args[:1] == ["pr"] and len(args) > 1 and args[1] in ("create", "ready", "edit"):
            sub, rest = args[1], args[2:]
            if sub == "edit" and not any(a.split("=", 1)[0] in GH_EDITS for a in rest):
                continue
            repo = flag_value(rest, "--repo", "-R")
            target = (
                flag_value(rest, "--head", "-H")
                if sub == "create"
                else next((m.group(1) for a in rest if (m := re.fullmatch(r"(?:\S*/pull/)?(\d+)/?", a))), "")
            )
            out.append(("pr", f"{repo}#{target}" if repo and target else f"{repo}#{target}@{here}"))
    return out


def expand_vars(command):
    """The command with each $NAME set by a literal assignment on the same line replaced by its value, each value read
    with the assignments before it, as the shell does; a value longer than PATH_MAX stays unexpanded."""
    vals = {}
    sub = lambda t: VAR.sub(lambda m: vals.get(m.group(1) or m.group(2), m.group(0)), t)
    for m in ASSIGN.finditer(command):
        value = sub(m.group(2).strip("\"'"))
        if len(value) <= 4096:
            vals[m.group(1)] = value
        else:
            vals.pop(m.group(1), None)
    return sub(command)


def shell_c(words, j):
    """True when words[j] is the -c flag of a shell (bash -lc, sh -l -c), not of another command such as grep -c."""
    if not re.fullmatch(r"-\w*c", words[j]):
        return False
    while j > 0 and words[j - 1].startswith("-"):
        j -= 1
    return j > 0 and words[j - 1].rsplit("/", 1)[-1] in SHELLS


def sed_files(command):
    """The files each `sed -i` on a command line writes; every word on the line when a target is not a literal path."""
    text = re.sub(r"(?m)^\s*#.*$", "", re.sub(r"\\\n", " ", command)).replace("`", " ; ")
    words = shell_words(text)
    if words is None:
        return WORD.findall(text) if SED_EDIT.search(text) else []
    files, i = [], 0
    while i < len(words):
        w, i = words[i], i + 1
        if w.startswith("#"):
            while i < len(words) and not is_op(words[i]):
                i += 1
        elif w.rsplit("/", 1)[-1] in ("sed", "gsed"):
            inplace = script = done = False
            operands = []
            while i < len(words) and not is_op(words[i]) and not words[i].startswith("#"):
                w = words[i]
                if done or w == "-" or not w.startswith("-"):
                    operands.append(w)
                elif w == "--":
                    done = True
                elif w in ("-e", "-f", "--expression", "--file"):
                    script, i = True, i + 1
                elif w[:2] in ("-e", "-f") or w.startswith(("--expression=", "--file=")):
                    script = True
                elif w.startswith("--in-place") or (not w.startswith("--") and re.search("[iI]", w)):
                    inplace = True
                    # BSD sed takes the backup suffix as its own word: -i '' or -I .bak
                    if w[-1] in "iI" and i + 1 < len(words) and (words[i + 1] == "" or words[i + 1].startswith(".")):
                        i += 1
                i += 1
            targets = operands if script else operands[1:]
            # an unclosed $( in an operand means shlex split a substitution with nested quotes
            if inplace and (
                not targets
                or any("$" in t or t in ("{}", "%") for t in targets)
                or any(o.count("(") > o.count(")") for o in operands if "$(" in o)
            ):
                return WORD.findall(text)
            if inplace:
                files += targets
        elif SED_EDIT.search(w) and ("$(" in w or (i >= 2 and (words[i - 2] == "eval" or shell_c(words, i - 2)))):
            # an in-place sed run from a string: eval, sh -c, or $( ) inside quotes
            return WORD.findall(text)
    return files


def py_paths(e, names, depth=0, seen=frozenset()):
    """The paths a Python expression can name, None standing for a part known only at run time."""
    join = lambda a, b, sep: None if b is None else b if a is None else a.rstrip("/") + sep + b
    if depth > 12:
        return {None}
    if isinstance(e, ast.Constant):
        return {e.value if isinstance(e.value, str) else None}
    if isinstance(e, ast.Name):
        # a name already on the chain adds nothing: each self-reference was a branch, N^12 in all
        if e.id in seen:
            return set()
        inner = seen | {e.id}
        out = set().union(*(py_paths(v, names, depth + 1, inner) for v in names.get(e.id, [])))
        return out or ({None} if not seen or e.id not in names else set())
    if isinstance(e, ast.JoinedStr):
        known = e.values and isinstance(e.values[-1], ast.Constant)
        return {"".join(v.value for v in e.values if isinstance(v, ast.Constant)) if known else None}
    if isinstance(e, ast.BinOp) and isinstance(e.op, (ast.Div, ast.Add)):
        sep = "/" if isinstance(e.op, ast.Div) else ""
        lefts, rights = py_paths(e.left, names, depth + 1, seen), py_paths(e.right, names, depth + 1, seen)
        return {join(a, b, sep) for a in lefts for b in rights}
    if isinstance(e, ast.Call):
        f = e.func
        fname = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
        parts = list(e.args)
        if fname in PATH_CALLS - {"Path", "PurePath", "PosixPath", "join"} and isinstance(f, ast.Attribute):
            parts = [f.value] + parts
        if fname in PATH_CALLS and parts:
            sep = "" if fname == "with_suffix" else "/"
            out = py_paths(parts[0], names, depth + 1, seen)
            for part in parts[1:]:
                out = {join(a, b, sep) for a in out for b in py_paths(part, names, depth + 1, seen)}
            return out
    return {None}


def py_targets(src):
    """The paths a Python script writes, None for one known only at run time; None when the script does not parse."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(src)
    except SyntaxError, ValueError:
        return None
    names = {}
    for n in ast.walk(tree):
        if isinstance(n, (ast.Assign, ast.AnnAssign, ast.NamedExpr)) and n.value is not None:
            for t in getattr(n, "targets", None) or [n.target]:
                if isinstance(t, ast.Name):
                    names.setdefault(t.id, []).append(n.value)
        elif isinstance(n, ast.For) and isinstance(n.target, ast.Name):
            items = n.iter.elts if isinstance(n.iter, (ast.List, ast.Tuple)) else [ast.Constant(None)]
            names.setdefault(n.target.id, []).extend(items)
    funcs = {n.name: n.args for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in funcs):
            continue
        # a starred call hides which value reaches which parameter, so its parameters stay unknown
        if any(isinstance(a, ast.Starred) for a in n.args) or any(k.arg is None for k in n.keywords):
            continue
        params = [a.arg for a in funcs[n.func.id].posonlyargs + funcs[n.func.id].args]
        for name, value in [*zip(params, n.args), *((k.arg, k.value) for k in n.keywords)]:
            names.setdefault(name, []).append(value)
    out = set()
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        f, args = n.func, n.args
        mod = f.value.id if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) else None
        fname = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
        target = mode = None
        if fname == "open" and (isinstance(f, ast.Name) or mod in ("io", "codecs")):
            target, mode = (args[0] if args else None), (args[1] if len(args) > 1 else None)
        elif fname == "open" and isinstance(f, ast.Attribute):
            target, mode = f.value, (args[0] if args else None)
        elif fname in ("write_text", "write_bytes") and isinstance(f, ast.Attribute):
            out |= py_paths(f.value, names)
        elif (mod, fname) in MOVES:
            out |= py_paths(args[1], names) if len(args) > 1 else {None}
        mode = mode or next((k.value for k in n.keywords if k.arg == "mode"), None)
        if target is not None and mode is not None:
            m = mode.value if isinstance(mode, ast.Constant) else "w"
            if isinstance(m, str) and set(m) & set("wax+"):
                out |= py_paths(target, names)
    return out


def py_writes_code(src):
    """True when a Python script writes a code file; a target known only at run time counts when the script names one."""
    targets = py_targets(src)
    if targets is None:
        targets = {w.group(1) or w.group(2) for w in WRITE_CALL.finditer(src)}
    if any(t is not None and product(t) for t in targets):
        return True
    return None in targets and any(product(p) for p in PATHLIKE.findall(src))


def python_c_scripts(command):
    """The script of each `python -c` on a command line."""
    words = shell_words(command) or []
    return [
        s
        for w, c, s in zip(words, words[1:], words[2:])
        if c == "-c" and re.fullmatch(r"python[\d.]*", w.rsplit("/", 1)[-1])
    ]


def shell_edits_code(command):
    """True when a Bash command writes a code file: a redirect, tee, sed -i, or a Python script with a write call."""
    live = expand_vars(unheredoc(command))
    words = shell_words(live) or []
    # a lone leading `cd DIR &&` is where a relative target lands
    lone = len(re.findall(r"\b(?:cd|pushd|chdir|ln)\b|\s-C\b", live)) == 1
    plain = words[1:2] and re.fullmatch(r"/[\w./-]+", words[1]) and ".." not in words[1]
    base = words[1].rstrip("/") if lone and plain and words[:1] == ["cd"] and words[2:3] == ["&&"] else ""

    def written(path):
        return product(f"{base}/{path}" if base and re.fullmatch(r"[\w.-]+", path) else path)

    if any(written(a or b) for a, b in TARGETS.findall(live)):
        return True
    if any(written(p) for p in sed_files(live)):
        return True
    for at, _, body, _, _ in heredocs(command):
        # only the heredoc fed to `python -` is a script; one fed to cat is text
        # the command this heredoc feeds starts after the last control operator; a redirect such as `2>&1` is none
        line = command[command.rfind("\n", 0, at) + 1 : at]
        line = re.sub(r"\\.|'[^']*'|\"(?:[^\"\\]|\\.)*\"", "_", line)  # quoted text is a word, whatever it holds
        while (blanked := re.sub(r"[$<>]\([^()]*\)", "_", line)) != line:
            line = blanked  # a `$(…)`, `<(…)` or `>(…)` is one word, its `)` no operator
        lex = shlex.shlex(line, posix=False, punctuation_chars=True)  # keeps quotes, so a quoted `;` is a word
        lex.whitespace_split, lex.commenters = True, ""
        try:
            words = list(lex)
            line = " ".join(words[max((i for i, w in enumerate(words) if w in CONTROL_OPS), default=-1) + 1 :])
        except ValueError:
            pass
        if STDIN_SCRIPT.search(line) and py_writes_code(body):
            return True
    return any(py_writes_code(s) for s in python_c_scripts(live))


# a closing ask the user, a rule or the harness already settled (rules.md, "Inside the ask")
ASK_LINE = re.compile(r"^\s*\d+[.)]\s+(.*)$", re.M)
SETTLED_ASK = re.compile(
    r"follow-?up\s+(?:\w+\s+)?(?:ticket|pr|pull request|story)"
    r"|\b(?:(?:shall|should|may|can)\s+I|want me to|ready to)\s+(?:go ahead and\s+)?(?:open|raise|create)\b"
    r"[^?\n]*\b(?:pr|pull request|ticket)s?\b"
    r"|\b(?:stay |keep (?:it )?|leave (?:it )?)open\b|\bwon.t do\b|\bfor your review\b",
    re.I,
)
# an offer of an extra; a choice ("a cap of 3 or 5?") or an outward write keeps its ask
EXTRA = re.compile(r"\bdo you want (?:me to|a|an)\b", re.I)
EXTRA_KEEPS = re.compile(r"\bor\b|\b(?:push|post|comment|send|publish|merge|deploy|reply|message)", re.I)
SETTLED_REASON = (
    "Rule `Inside the ask` in .claude/parts/core/rules/core.md: this closing ask is one the user, a rule or the harness "
    "already settled: «{}». Do what the ask implies, or make it one `**Could do:**` or `**Filed:**` line with "
    "no question mark, then end the turn. A design fork with a business trade-off, a fact only the user holds, "
    "or the one ask before a write that leaves the machine stays: end the turn with it unchanged."
)


def settled_ask(text):
    """The first numbered closing line holding an ask a rule already settles."""
    for m in ASK_LINE.finditer(text or ""):
        line = m.group(1)
        if "?" in line and (SETTLED_ASK.search(line) or (EXTRA.search(line) and not EXTRA_KEEPS.search(line))):
            return line.strip()
    return None


def stop(data):
    if data.get("stop_hook_active") or data.get("hook_event_name") == "SubagentStop":
        return 0
    calls, text = last_turn(data.get("transcript_path", ""))
    text = data.get("last_assistant_message") or text  # the transcript can lag the final reply at Stop
    session = data.get("session_id")
    reasons = []
    worked = checked = False
    for name, ti in calls:
        path = str(ti.get("file_path", ""))
        cmd = str(ti.get("command", ""))
        if name in ("Edit", "MultiEdit", "Write") and product(path):
            worked = True
        if name == "Bash":
            if shell_edits_code(cmd):
                worked = True
            if CHECK.search(cmd) or any(d.search(cmd) for d in DECLARED):
                checked = True
        if name == "Agent" and re.search(r"test", json.dumps(ti), re.I):
            checked = True
    # the size and answer lines carry a done claim; a word in the asks or the confidence line does not
    lines = [line for line in (text or "").splitlines() if line.strip() and not TRAILER.match(line)]
    head = "\n".join(lines[:3])
    if worked and not checked and CLAIM.search(head) and once(session, "stop", STOP_COOLDOWN_S):
        reasons.append(
            f"This turn edited code, ran no check and reports done: meet `## A code change` in {DOC_PATH} "
            f"yourself, then report only the items not met, one line each."
        )
    ask = settled_ask(text)
    if ask and once(session, "ask:" + hashlib.sha1(ask.encode()).hexdigest()[:12], STOP_COOLDOWN_S):
        reasons.append(SETTLED_REASON.format(ask[:200]))
    if reasons:
        print(json.dumps({"decision": "block", "reason": "\n\n".join(reasons)}))
    return 0


def main():
    data = json.load(sys.stdin)
    if data.get("hook_event_name") in ("Stop", "SubagentStop"):
        return stop(data)
    return pre(data)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
