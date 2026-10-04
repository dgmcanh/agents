#!/usr/bin/env python3
"""Definition of Done gate: every submission of work meets ../docs/definition-of-done.md before it goes through.
PreToolUse: a push, a pull request or a tracker transition is refused once with its checklist; a status cell is checked. Stop: a done claim after a code edit is sent back once."""
import hashlib, json, os, re, sys, tempfile, time

DOD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "definition-of-done.md")
DOC_PATH = "docs/agents/definition-of-done.md"
WINDOW_S = 20 * 60
AT = r"(?:^|[;&|(`]\s*|\$\(\s*)"
HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n\s*\1\b", re.S)
COMMIT = re.compile(AT + r"(?:\w+=\S+\s+)*git\s+(?:-C\s+\S+\s+)?commit\b", re.M)
PUSH = re.compile(AT + r"(?:\w+=\S+\s+)*git\s+(?:-C\s+\S+\s+)?push\b", re.M)
PR = re.compile(AT + r"(?:\w+=\S+\s+)*gh\s+pr\s+(?:create|ready)\b", re.M)
CODE = re.compile(r"\.(ts|tsx|js|jsx|mjs|cjs|py|go|java|rb|rs|c|h|cc|cpp|cs|php|sh|zsh|sql|tf|kt|swift)$")
STATUS = re.compile(r"^(pass|verified|built|fixed|done)\b", re.I)
PATHLIKE = re.compile(r"[\w./-]+\.\w+")
# scratch and temp files are not the product
SCRATCH = re.compile(r"(?:^|/)(?:scratchpad|tmp|private/tmp)/")
# what a shell edit writes: a redirect or tee names its target; sed -i and a stdin script name theirs anywhere
TARGETS = re.compile(r"(?:^|[^\d&>])>>?\s*[\"']?([^\s;&|\"']+)|\btee\s+(?:-a\s+)?[\"']?([^\s;&|\"']+)")
SCRIPT_EDIT = re.compile(r"\b(sed -i|python3? -(?:\s|$))")
CLAIM = re.compile(r"\b(done|finished|completed?|fixed|verified|implemented|shipped|ready (?:for|to)|all (?:pass|green)|passes)\b", re.I)


def section(title):
    try:
        text = open(DOD, encoding="utf-8").read()
    except OSError:
        return f"(read {DOC_PATH})"
    m = re.search(rf"^## {re.escape(title)}\b.*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else f"(see `## {title}` in {DOC_PATH})"


def once(session, key):
    """True the first time a key is seen in a session within the window: the call is refused once."""
    folder = os.path.join(tempfile.gettempdir(), "claude-dod-gate")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, re.sub(r"[^\w-]", "_", session or "none") + ".json")
    try:
        seen = json.load(open(path))
    except (OSError, ValueError):
        seen = {}
    now = time.time()
    seen = {k: t for k, t in seen.items() if now - t < WINDOW_S}
    first = key not in seen
    if first:
        seen[key] = now
    json.dump(seen, open(path, "w"))
    return first


def refuse_once(data, key, titles, what):
    if not once(data.get("session_id"), hashlib.sha1(key.encode()).hexdigest()):
        return 0
    body = "\n\n".join(f"## {t}\n{section(t)}" for t in titles)
    print(f"Definition of Done, before {what}. Check every item below. When each one holds, repeat the same call "
          f"unchanged and it goes through; when one does not, finish the work first. Source: {DOC_PATH}\n\n{body}",
          file=sys.stderr)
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
            kinds.add("A test case result")
            if not c[5]:
                problems.append(f"`{c[0]}` is set to pass with no evidence in its Evidence cell")
        elif any(x.lower() == "verified" for x in c) and re.match(r"^(D|DW|BUG|[A-Z]+-)\S*\d", c[0] or ""):
            kinds.update(("A defect", "A re-test"))
            if not c[-1]:
                problems.append(f"`{c[0]}` is set to verified with an empty last cell; name the fix and the re-run")
        else:
            kinds.add("A code change")
    return problems, kinds


def pre(data):
    tool = data.get("tool_name", "")
    ti = data.get("tool_input", {}) or {}
    if tool == "Bash":
        command = ti.get("command", "") or ""
        live = HEREDOC.sub(lambda m: m.group(0).split("\n", 1)[0], command)
        # a local commit goes through; what it holds is checked when it leaves the machine
        leaves = ["A commit", "A pull request or anything that leaves the machine"]
        if PR.search(live):
            return refuse_once(data, "pr:" + command, leaves, "this pull request")
        if PUSH.search(live):
            return refuse_once(data, "push:" + command, leaves, "this push")
        return 0
    if tool.endswith("transitionJiraIssue"):
        return refuse_once(data, "jira:" + json.dumps(ti, sort_keys=True), ["A tracker transition"], "this transition")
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
        if kinds:
            text = "\n\n".join(f"## {k}\n{section(k)}" for k in sorted(kinds))
            out = {"hookEventName": "PreToolUse",
                   "additionalContext": f"Definition of Done for the status you are setting ({DOC_PATH}):\n\n{text}"}
            print(json.dumps({"hookSpecificOutput": out}))
    return 0


def last_turn(path):
    """The tool calls and the final text of the assistant since the last human prompt."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 4_000_000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return [], ""
    calls, text = [], ""
    for line in reversed(lines):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") == "user" and not d.get("isMeta"):
            c = d.get("message", {}).get("content")
            if isinstance(c, str) and not c.startswith("<"):
                break
        if d.get("type") == "assistant":
            for b in d.get("message", {}).get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    calls.append((b.get("name"), b.get("input") or {}))
                elif isinstance(b, dict) and b.get("type") == "text" and not text:
                    text = b.get("text", "")
    return calls, text


def stop(data):
    if data.get("stop_hook_active"):
        return 0
    calls, text = last_turn(data.get("agent_transcript_path") or data.get("transcript_path", ""))
    # only a product code edit counts as work; docs, logs and scratch files do not
    product = lambda p: bool(CODE.search(p)) and not SCRATCH.search(p)
    worked = False
    for name, ti in calls:
        path = str(ti.get("file_path", ""))
        cmd = str(ti.get("command", ""))
        if name in ("Edit", "MultiEdit", "Write") and product(path):
            worked = True
        if name == "Bash":
            live = HEREDOC.sub(lambda m: m.group(0).split("\n", 1)[0], cmd)
            written = [a or b for a, b in TARGETS.findall(live)]
            if (COMMIT.search(cmd) or PR.search(cmd) or any(product(p) for p in written)
                    or (SCRIPT_EDIT.search(live) and any(product(p) for p in PATHLIKE.findall(cmd)))):
                worked = True
    if not (worked and CLAIM.search(text or "")):
        return 0
    titles = ["A code change", "A finished job"]
    reason = (f"Before you report this as done, hold it against the Definition of Done ({DOC_PATH}): "
              f"the sections below, and `## A test case result` if this turn set one. "
              f"Name in your report the items you checked and how; anything not met is not done, so say so or finish it.\n\n"
              + "\n\n".join(f"## {t}\n{section(t)}" for t in titles))
    print(json.dumps({"decision": "block", "reason": reason}))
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
