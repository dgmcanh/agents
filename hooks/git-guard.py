#!/usr/bin/env -S uv run --script
"""PreToolUse guard on Bash for the git rules in ../rules.md, checked before the command runs.

Refuses `gh pr merge`, `--no-verify`, and a commit message that is not a Conventional Commits summary
line (a body is refused; trailers stay). Turns a force push into a question for the user. Fails open.
"""

import json, re, sys

TYPES = "feat|fix|chore|docs|refactor|test|perf|build|ci|style|revert"
HEADER = re.compile(rf"^(?:(?:{TYPES})(?:\([\w./ -]+\))?!?: \S.*|Merge .+|Revert .+)$")
TRAILER = re.compile(r"^[A-Z][\w-]+: .+$")
MAX = 100
# A command word starts the command or follows a separator, so a mention inside a string does not match.
AT = r"(?:^|[;&|(`]\s*|\$\(\s*)"
HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n\s*\1\b", re.S)
MERGE = re.compile(AT + r"gh\s+pr\s+merge\b", re.M)
NO_VERIFY = re.compile(AT + r"git\s[^\n;&|]*\s--no-verify\b", re.M)
FORCE = re.compile(AT + r"git\s+(?:-C\s+\S+\s+)?push\b[^\n;&|]*(\s--force(?:-with-lease)?\b|\s-f\b|\s\+\S)", re.M)
KEYWORDS = {"then", "do", "else", "elif", "{", "!", "time"}
ASSIGN = re.compile(r"^[A-Za-z_]\w*=")
COMMIT = re.compile(AT + r"git\s+(?:-C\s+\S+\s+)?commit\b", re.M)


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
                    buf.append(text[i])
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
    print(reason, file=sys.stderr)
    return 2


def ask(reason):
    out = {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": reason}
    print(json.dumps({"hookSpecificOutput": out}))
    return 0


def main():
    data = json.load(sys.stdin)
    command = (data.get("tool_input", {}) or {}).get("command", "") or ""
    run = live(command)
    if MERGE.search(run):
        return deny(
            "Refused: merging a pull request is the user's, never an agent's (../agents/rules.md). Report the PR as ready instead."
        )
    if NO_VERIFY.search(run):
        return deny(
            "Refused: `--no-verify` skips the repository's commit hooks. Fix what the hook reports and commit again."
        )
    if FORCE.search(run):
        return ask(
            "Force push: a pushed branch is append-only (../agents/rules.md). The only allowed case is the stacked-PR flow that the workspace's .claude/docs/pr-workflow.md owns, and it needs the user's yes."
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
