#!/usr/bin/env python3
"""Definition of Done gate: a push, a pull request or a tracker transition is refused once with a one-line pointer at its section;
a status cell is checked; a done claim after a code edit with no check run is sent back once per cooldown. Never prints the doc."""
import hashlib, json, os, re, sys, tempfile, time

DOC_PATH = "docs/agents/definition-of-done.md"
WINDOW_S = 20 * 60
STOP_COOLDOWN_S = 30 * 60
LEAVES = "Anything that leaves the machine"
AT = r"(?:^|[;&|(`]\s*|\$\(\s*)"
HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n\s*\1\b", re.S)
PUSH = re.compile(AT + r"(?:\w+=\S+\s+)*git\s+(?:-C\s+\S+\s+)?push\b", re.M)
PR = re.compile(AT + r"(?:\w+=\S+\s+)*gh\s+pr\s+(?:create|ready)\b", re.M)
CODE = re.compile(r"\.(ts|tsx|js|jsx|mjs|cjs|py|go|java|rb|rs|c|h|cc|cpp|cs|php|sh|zsh|sql|tf|kt|swift)$")
STATUS = re.compile(r"^(pass|verified|built|fixed|done)\b", re.I)
PATHLIKE = re.compile(r"[\w./-]+\.\w+")
# scratch and temp files are not the product
SCRATCH = re.compile(r"(?:^|/)(?:scratchpad|tmp|private/tmp)/")
# what a shell edit writes: a redirect or tee names its target; sed -i names its files on the line
TARGETS = re.compile(r"(?:^|[^\d&>])>>?\s*[\"']?([^\s;&|\"']+)|\btee\s+(?:-a\s+)?[\"']?([^\s;&|\"']+)")
SED_EDIT = re.compile(r"\bsed\s+-i\b")
STDIN_SCRIPT = re.compile(r"\bpython3?\s+-(?:\s|$)")
# a write call in a stdin script, with its literal path when it has one
WRITE_CALL = re.compile(r"\bopen\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"][wa]|Path\(\s*['\"]([^'\"]+)['\"]\s*\)\.write_(?:text|bytes)\(|\.write_(?:text|bytes)\(|\bos\.(?:replace|rename)\(|\bshutil\.(?:copy|move)")
CHECK = re.compile(r"\b(vitest|jest|mocha|pytest|cargo\s+(?:test|clippy)|go\s+test|bun\s+test|npm\s+(?:test|run\s+(?:test|lint|typecheck|check|build))|pnpm\s+(?:test|lint|typecheck|check|run\s+(?:test|lint|typecheck|check|build))|yarn\s+(?:test|lint)|npx\s+(?:tsc|eslint|vitest|jest|prettier|playwright)|tsc\b|eslint\b|prettier\s+--check|ruff|mypy|rspec|phpunit|mvn\s+(?:test|verify)|gradle\s+test|als\s+(?:e2e|int-tests|admin-e2e))")
CLAIM = re.compile(r"\b(done|finished|completed?|fixed|verified|implemented|shipped|ready (?:for|to)|all (?:pass|green)|passes)\b", re.I)


def once(session, key, window=WINDOW_S):
    """True the first time a key is seen in a session within the window."""
    folder = os.path.join(tempfile.gettempdir(), "claude-dod-gate")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, re.sub(r"[^\w-]", "_", session or "none") + ".json")
    try:
        seen = json.load(open(path))
    except (OSError, ValueError):
        seen = {}
    now = time.time()
    seen = {k: t for k, t in seen.items() if now - t < max(window, WINDOW_S, STOP_COOLDOWN_S)}
    first = key not in seen or now - seen[key] >= window
    if first:
        seen[key] = now
    json.dump(seen, open(path, "w"))
    return first


def refuse_once(data, key, title, what):
    if not once(data.get("session_id"), hashlib.sha1(key.encode()).hexdigest()):
        return 0
    print(f"Definition of Done, before {what}: meet `## {title}` in {DOC_PATH}, then repeat the same call unchanged.",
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


def pre(data):
    tool = data.get("tool_name", "")
    ti = data.get("tool_input", {}) or {}
    if tool == "Bash":
        command = ti.get("command", "") or ""
        live = HEREDOC.sub(lambda m: m.group(0).split("\n", 1)[0], command)
        if PR.search(live):
            return refuse_once(data, "pr:" + command, LEAVES, "this pull request")
        if PUSH.search(live):
            return refuse_once(data, "push:" + command, LEAVES, "this push")
        return 0
    if tool.endswith("transitionJiraIssue"):
        return refuse_once(data, "jira:" + json.dumps(ti, sort_keys=True), LEAVES, "this transition")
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
            out = {"hookEventName": "PreToolUse",
                   "additionalContext": f"The status you are setting is done per {titles} in {DOC_PATH}."}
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
            lines = f.read().decode("utf-8", "replace").splitlines()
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


def shell_edits_code(command):
    """True when a Bash command writes a code file: a redirect, tee, sed -i, or a stdin script with a write call."""
    live = HEREDOC.sub(lambda m: m.group(0).split("\n", 1)[0], command)
    if any(product(a or b) for a, b in TARGETS.findall(live)):
        return True
    if SED_EDIT.search(live) and any(product(p) for p in PATHLIKE.findall(live)):
        return True
    if not STDIN_SCRIPT.search(live):
        return False
    for m in HEREDOC.finditer(command):
        body = m.group(2)
        for w in WRITE_CALL.finditer(body):
            target = w.group(1) or w.group(2)
            if target is None and any(product(p) for p in PATHLIKE.findall(body)):
                return True
            if target is not None and product(target):
                return True
    return False


def stop(data):
    if data.get("stop_hook_active") or data.get("hook_event_name") == "SubagentStop":
        return 0
    calls, text = last_turn(data.get("transcript_path", ""))
    worked = checked = False
    for name, ti in calls:
        path = str(ti.get("file_path", ""))
        cmd = str(ti.get("command", ""))
        if name in ("Edit", "MultiEdit", "Write") and product(path):
            worked = True
        if name == "Bash":
            if shell_edits_code(cmd):
                worked = True
            if CHECK.search(cmd):
                checked = True
        if name == "Agent" and re.search(r"test", json.dumps(ti), re.I):
            checked = True
    if not worked or checked or not CLAIM.search(text or ""):
        return 0
    if not once(data.get("session_id"), "stop", STOP_COOLDOWN_S):
        return 0
    reason = (f"This turn edited code, ran no check and reports done: meet `## A code change` in {DOC_PATH} yourself, "
              f"then report only the items not met, one line each.")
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
