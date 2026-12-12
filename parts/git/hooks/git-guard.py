#!/usr/bin/env -S uv run --script
"""PreToolUse guard on Bash for the git rules in .claude/parts/git/rules/git.md, checked before the command runs.

Refuses a pull request merge (`gh pr merge` at any command position, also under a wrapper, `sh -c` or `eval`; the
REST merge endpoints through gh api or curl; the GraphQL merge mutations), `--no-verify`, a `git stash pop`, `apply` or `drop`
that names no entry (the stash list is shared by every worktree), and a commit message that is not a Conventional Commits summary
line (a body is refused; trailers stay), and a `gh pr create` or `gh pr edit` title too long for that header once GitHub appends ` (#<number>)`. Turns a force push into a question for the user. Fails open.
"""

import json, re, sys

TYPES = "feat|fix|chore|docs|refactor|test|perf|build|ci|style|revert"
HEADER = re.compile(rf"^(?:(?:{TYPES})(?:\([\w./ -]+\))?!?: \S.*|Merge .+|Revert .+)$")
TRAILER = re.compile(r"^[A-Z][\w-]+: .+$")
MAX = 100
TITLE_MAX = MAX - len(" (#1234)")  # GitHub appends the PR number to a squash merge's title
# A command word starts the command or follows a separator, so a mention inside a string does not match.
AT = r"(?:^|[;&|(`]\s*|\$\(\s*)"
HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n\s*\1\b", re.S)
WRAPPERS = {"xargs", "env", "nohup", "command", "exec", "time", "sudo", "timeout", "nice"}
WRAPPER_VALUED = {"-I", "-n", "-L", "-P", "-d", "-s", "-E", "-a", "-u", "-g", "-k"}
GH_VALUED = {"-R", "--repo", "-X", "--method", "-f", "-F", "--field", "--raw-field", "-H", "--header", "--input"}
GH_VALUED |= {"-q", "--jq", "-t", "--template", "--hostname", "--cache", "-p", "--preview"}
REST_MERGE = re.compile(r"pulls/[^/\s]+/merge/?(?:$|[?#])|/merges/?(?:$|[?#])")
MUTATION = re.compile(r"\b(?:mergePullRequest|enablePullRequestAutoMerge|mergeBranch)\b")
SHELLS = {"sh", "bash", "zsh", "dash"}
SUBST = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
NO_VERIFY = re.compile(AT + r"git\s[^\n;&|]*\s--no-verify\b", re.M)
FORCE = re.compile(AT + r"git\s+(?:-C\s+\S+\s+)?push\b[^\n;&|]*(\s--force(?:-with-lease)?\b|\s-f\b|\s\+\S)", re.M)
KEYWORDS = {"if", "while", "until", "then", "do", "else", "elif", "{", "!", "time"}
ASSIGN = re.compile(r"^[A-Za-z_]\w*=")
COMMIT = re.compile(AT + r"git\s+(?:-C\s+\S+\s+)?commit\b", re.M)
GIT_VALUED = {
    "-C",
    "-c",
    "--git-dir",
    "--work-tree",
    "--namespace",
    "--exec-path",
    "--attr-source",
    "--super-prefix",
    "--config-env",
}
REDIRECT = re.compile(r"\d*[<>]")
BARE_REDIRECT = re.compile(r"\d*[<>]+&?")
STASH_ENTRY = re.compile(r"stash@\{\d+\}|\d+|[0-9a-f]{7,40}")


def blank(command):
    """The command with heredoc bodies blanked, and each body with the offset of its `<<` in that text."""
    out, docs, last = "", [], 0
    for m in HEREDOC.finditer(command):
        out += command[last : m.start()]
        docs.append((len(out), m.group(2).strip("\n")))
        out += m.group(0).split("\n", 1)[0]
        last = m.end()
    return out + command[last:], docs


def live(command):
    """The command with heredoc bodies blanked, so only what the shell runs is matched."""
    return blank(command)[0]


def words(text):
    """Shell words as (offset, word, expands); a separator comes back with expands None. Stops at an unclosed quote."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c in " \t":
            i += 1
        elif text.startswith("\\\n", i):
            i += 2
        elif c == "#":
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif c in ";&|()\n":
            j = i + 2 if c in "&|" and text[i + 1 : i + 2] == c else i + 1
            out.append((i, text[i:j], None))
            i = j
        else:
            start, buf, exp, quote = i, [], False, None
            while i < n and (quote or text[i] not in " \t;&|()\n"):
                c = text[i]
                if quote == "'" and c != "'" or quote == '"' and c not in '"\\':
                    exp |= quote == '"' and c in "$`"
                    buf.append(c)
                elif c == quote:
                    quote = None
                elif c == "\\" and i + 1 < n:
                    i += 1
                    buf.append(text[i] if text[i] != "\n" else "")
                elif c in "'\"":
                    quote = c
                else:
                    exp |= c in "$`"
                    buf.append(c)
                i += 1
            if quote:
                return out
            out.append((start, "".join(buf), exp))
    return out


def at_command(ws, k):
    """True when word k starts a command: after a separator, a compound keyword or `NAME=value` prefixes."""
    while k and ws[k - 1][2] is not None and ASSIGN.match(ws[k - 1][1]):
        k -= 1
    if not k or ws[k - 1][2] is None:
        return True
    return ws[k - 1][1] in KEYWORDS and not ws[k - 1][2] and at_command(ws, k - 1)


def commits(text):
    """The arguments of each `git [-C x] commit` at a command position, with its start and end offsets."""
    ws = words(text)
    for k, (pos, w, e) in enumerate(ws):
        if w != "git" or e is None or not at_command(ws, k):
            continue
        j = k + 1
        while j + 1 < len(ws) and ws[j][1] in ("-C", "-c"):
            j += 2
        if j < len(ws) and ws[j][1] == "commit":
            rest = ws[j + 1 :]
            stop = next((i for i, x in enumerate(rest) if x[2] is None), len(rest))
            yield rest[:stop], pos, rest[stop][0] if stop < len(rest) else len(text)


def messages(command):
    """The message of each commit in the command that we can read."""
    text, docs = blank(command)
    for found in commits(text):
        msg = message(found, docs)
        if msg is not None:
            yield msg


def message(found, docs):
    """The message one commit passes, or None when it passes none we can read."""
    args, start, end = found
    doc = next((body for at, body in docs if start < at < end), None)
    parts, i = [], 0
    while i < len(args):
        w = args[i][1]
        if re.fullmatch(r"-[a-zA-Z]*m|--message", w) and i + 1 < len(args):
            i += 1
            value, exp = args[i][1], args[i][2]
            if not exp:
                parts.append(value)
            elif value.startswith("$(cat") and doc is not None:
                parts.append(doc)
            elif not parts:
                return None
        elif w.startswith("--message="):
            if args[i][2]:
                return None
            parts.append(w.split("=", 1)[1])
        elif re.fullmatch(r"-[a-zA-Z]*F|--file", w) and i + 1 < len(args):
            path = args[i + 1][1]
            if path == "-":
                return doc
            try:
                return open(path, encoding="utf-8").read().strip("\n")
            except OSError, UnicodeDecodeError:
                return None
        i += 1
    return "\n\n".join(parts) if parts else None


def plain(c, i, valued):
    """Index of the first word from i that is not an option, an option's value or a NAME=value."""
    while i < len(c):
        if c[i] in valued:
            i += 2
        elif c[i].startswith("-") or ASSIGN.match(c[i]):
            i += 1
        else:
            break
    return i


def method(c, flags, data):
    """The HTTP method a gh api or curl call uses: its flag's value, else POST when it sends data, else GET."""
    for i, x in enumerate(c):
        for f in flags:
            if x == f and i + 1 < len(c):
                return c[i + 1].upper()
            if x.startswith(f) and len(x) > len(f):
                return x[len(f) :].lstrip("=").upper()
    return "POST" if any(x.split("=")[0] in data for x in c) else "GET"


def unwrap(c):
    """One command's words from the command a wrapper such as xargs, env or timeout runs."""
    i = 0
    while i < len(c) and c[i].rsplit("/", 1)[-1] in WRAPPERS:
        i = plain(c, i + 1, WRAPPER_VALUED)
        if i < len(c) and re.fullmatch(r"\d+(?:\.\d+)?[smhd]?", c[i]):
            i += 1
    return c[i:]


def nested(c, doc, depth, finds):
    """For a shell or eval, whether finds sees its command in the text that runs; None for any other command."""
    name = c[0].rsplit("/", 1)[-1] if c else ""
    if name in SHELLS:
        for j in range(1, len(c)):
            if re.fullmatch(r"-\w*c", c[j]) and j + 1 < len(c):
                return finds(c[j + 1], depth + 1)
            if not c[j].startswith(("-", "<", ">")):
                return False
        return bool(doc) and finds(doc, depth + 1)
    if name == "eval":
        return finds(" ".join(c[1:]), depth + 1)
    return None


def runs_bare_stash(c, doc, depth):
    """True when one command's words take a stash entry with `pop`, `apply` or `drop` and name none."""
    c = unwrap(c)
    inner = nested(c, doc, depth, stashing)
    if inner is not None:
        return inner
    if not c or c[0].rsplit("/", 1)[-1] != "git":
        return False
    j = plain(c, 1, GIT_VALUED)
    if c[j : j + 1] != ["stash"] or c[j + 1 : j + 2] not in (["pop"], ["apply"], ["drop"]):
        return False
    return not any(STASH_ENTRY.fullmatch(x) for x in operands(c[j + 2 :]))


def operands(args):
    """The words a command takes, with each redirect and its target left out."""
    out, target = [], False
    for x in args:
        m = REDIRECT.search(x)
        if target or m is None:
            out += [] if target else [x]
            target = False
            continue
        out += [x[: m.start()]] if m.start() else []
        target = bool(BARE_REDIRECT.fullmatch(x[m.start() :]))
    return out


def runs_merge(c, doc, depth):
    """True when one command's words merge a pull request or a branch; doc is the heredoc body it reads."""
    c = unwrap(c)
    inner = nested(c, doc, depth, merging)
    if inner is not None:
        return inner
    name = c[0].rsplit("/", 1)[-1] if c else ""
    if name == "gh" and c[1:2] == ["pr"]:
        j = plain(c, 2, GH_VALUED)
        return j < len(c) and c[j] == "merge"
    if name == "gh" and c[1:2] == ["api"]:
        j = plain(c, 2, GH_VALUED)
        if j < len(c) and c[j] == "graphql":
            return bool(MUTATION.search(" ".join(c) + "\n" + doc))
        gh_data = {"-f", "-F", "--field", "--raw-field", "--input"}
        return j < len(c) and bool(REST_MERGE.search(c[j])) and method(c, ("-X", "--method"), gh_data) != "GET"
    if name == "curl":
        curl_data = {"-d", "--data", "--data-raw", "--data-binary", "--json"}
        hits = any(x.startswith("http") and REST_MERGE.search(x) for x in c)
        return hits and method(c, ("-X", "--request"), curl_data) != "GET"
    return False


def merging(command, depth=0):
    """True when any command in the text merges a pull request or a branch on GitHub, read word by word."""
    return walk(command, runs_merge, merging, depth)


def stashing(command, depth=0):
    """True when any command in the text takes a stash entry it does not name, read word by word."""
    return walk(command, runs_bare_stash, stashing, depth)


def walk(command, runs, finds, depth):
    """True when runs holds for any command in the text, command substitutions included."""
    if depth > 3:
        return False
    text, docs = blank(command)
    ws = words(text)
    for k, (pos, w, e) in enumerate(ws):
        if e is None:
            continue
        if e:
            if any(finds(m.group(1) or m.group(2) or "", depth + 1) for m in SUBST.finditer(w)):
                return True
            a = text.find("`", pos)
            b = text.find("`", a + 1) if w.count("`") % 2 else -1
            if b > a >= 0 and finds(text[a + 1 : b], depth + 1):
                return True
        if ASSIGN.match(w) or w in KEYWORDS or not at_command(ws, k):
            continue
        end = next((j for j in range(k, len(ws)) if ws[j][2] is None), len(ws))
        stop = ws[end][0] if end < len(ws) else len(text)
        doc = "\n".join(body for at, body in docs if pos <= at < stop)
        if runs([x[1] for x in ws[k:end]], doc, depth):
            return True
    return False


def assigned(ws, k, name):
    """The literal value a standalone `NAME=value` before word k last gave name; None when unset or built by the shell."""
    value = None
    for i in range(k):
        _, w, e = ws[i]
        if e is None or not ASSIGN.match(w) or not at_command(ws, i) or w.split("=", 1)[0] != name:
            continue
        n = next((x for x in range(i + 1, k) if ws[x][2] is None or not ASSIGN.match(ws[x][1])), k)
        if n < k and ws[n][2] is not None:
            continue  # a prefix to a command: gone when that command ends
        value = None if e else w.split("=", 1)[1]
    return value


def pr_titles(command):
    """The title each `gh pr create` or `gh pr edit` sets that we can read: a literal, or a variable set in the command."""
    ws = words(blank(command)[0])
    for k, (_, w, e) in enumerate(ws):
        if w.rsplit("/", 1)[-1] != "gh" or e is None or not at_command(ws, k):
            continue
        j = k + 1
        while j < len(ws) and ws[j][2] is not None and ws[j][1].startswith("-"):
            j += 2 if ws[j][1] in GH_VALUED else 1
        if [x[1] for x in ws[j : j + 2]] not in (["pr", "create"], ["pr", "edit"]):
            continue
        args = ws[j + 2 : next((i for i in range(j, len(ws)) if ws[i][2] is None), len(ws))]
        for i, (_, a, x) in enumerate(args):
            if a in ("--title", "-t"):
                if i + 1 >= len(args):
                    continue
                title, exp = args[i + 1][1:]
            elif a.startswith("--title="):
                title, exp = a.split("=", 1)[1], x
            elif a.startswith("-t"):
                title, exp = a[2:], x
            else:
                continue
            if exp:
                m = re.fullmatch(r"\$\{?([A-Za-z_]\w*)\}?", title)
                title = assigned(ws, k, m.group(1)) if m else None
            if title is not None:
                yield title


def problems(msg):
    lines = msg.splitlines()
    header = lines[0].strip() if lines else ""
    out = []
    if not HEADER.match(header):
        out.append(
            f"the header `{header[:80]}` is not `<type>(<scope>): <summary>` with type one of {TYPES.replace('|', ', ')}"
        )
    if len(header) > MAX:
        out.append(f"the header is {len(header)} characters; the limit is {MAX}")
    body = [l for l in lines[1:] if l.strip() and not TRAILER.match(l.strip())]
    if body:
        out.append(
            f"it has a body (`{body[0].strip()[:60]}`); the message is the summary line only, plus trailers such as Co-Authored-By"
        )
    return out


def deny(reason):
    print(f"{reason} Nothing in this call ran, the steps chained before it included.", file=sys.stderr)
    return 2


def ask(reason):
    out = {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": reason}
    print(json.dumps({"hookSpecificOutput": out}))
    return 0


def main():
    data = json.load(sys.stdin)
    command = (data.get("tool_input", {}) or {}).get("command", "") or ""
    run = live(command)
    if merging(command):
        return deny(
            "Refused: merging a pull request is the user's, never an agent's (.claude/parts/pr-workflow/rules/pr-workflow.md). Report the PR as ready instead."
        )
    if NO_VERIFY.search(run):
        return deny(
            "Refused: `--no-verify` skips the repository's commit hooks. Fix what the hook reports and commit again."
        )
    if stashing(command):
        return deny(
            "Refused: a `git stash pop`, `apply` or `drop` that names no entry takes `stash@{0}`, and every worktree "
            "and session of the repository shares one stash list, so the top entry may be another session's "
            "(git-worktree docs: refs under `refs/` are shared). Name the entry you pushed, as `stash@{n}` from "
            "`git stash list` or its commit, or set work aside as a commit on your own branch instead."
        )
    if FORCE.search(run):
        return ask(
            "Force push: a pushed branch is append-only (.claude/parts/git/rules/git.md). The only allowed case is the stacked-PR flow that .claude/parts/pr-workflow/docs/pr-workflow.md owns, and it needs the user's yes."
        )
    for title in pr_titles(command):
        if len(title) > TITLE_MAX:
            return deny(
                f"Refused: the PR title is {len(title)} characters; the limit is {TITLE_MAX}, since a squash merge makes `<title> (#<number>)` the commit header and a header holds {MAX} (.claude/parts/git/rules/git.md, Commits). Shorten it and send the same call."
            )
    for msg in messages(command):
        found = problems(msg)
        if found:
            return deny(
                "Refused commit message: "
                + "; ".join(found)
                + ". Compliant: `fix(<scope>): <one-line summary>`, plus any id the workspace requires, then a blank line and the Co-Authored-By trailer. Details go in the PR description."
            )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
