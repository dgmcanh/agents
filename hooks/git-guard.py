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
COMMIT = re.compile(AT + r"git\s+(?:-C\s+\S+\s+)?commit\b", re.M)


def live(command):
    """The command with heredoc bodies blanked, so only what the shell runs is matched."""
    return HEREDOC.sub(lambda m: m.group(0).split("\n", 1)[0], command)


def message(command):
    """The commit message the command passes, or None when it passes none we can read."""
    m = COMMIT.search(live(command))
    if not m:
        return None
    start = command.find(m.group(0).lstrip(";&|(`$ \t\n"))
    rest = command[start:]
    doc = HEREDOC.search(rest)
    head = rest.split("\n", 1)[0]
    if doc and ("-F" in head or "--file" in head or "$(cat" in head):
        return doc.group(2).strip("\n")
    parts = [
        p[1] for p in re.findall(r"(?:-[a-zA-Z]*m|--message)\s+(['\"])(.*?)\1", re.split(r"&&|;|\|\|", head)[0], re.S)
    ]
    if parts:
        return "\n\n".join(parts)
    f = re.search(r"(?:-F|--file)\s+([^\s;&|]+)", head)
    if f and f.group(1) != "-":
        try:
            return open(f.group(1), encoding="utf-8").read().strip("\n")
        except OSError:
            return None
    return None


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
            "Force push: a pushed branch is append-only (../agents/rules.md). The only allowed case is the stacked-PR flow that the workspace's docs/agents/pr-workflow.md owns, and it needs the user's yes."
        )
    msg = message(command)
    if msg is None:
        return 0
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
