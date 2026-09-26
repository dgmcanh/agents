#!/usr/bin/env python3
"""Guard for the Plain English rule "do not count the things you are about to name".

Two events, one scanner. PreToolUse on Edit/MultiEdit/Write refuses a markdown write whose new
text counts named things, and states the rule once per session on the first markdown Read or
write. PostToolUse on Bash re-reads every markdown file the command named and touched, and
blocks on the lines that write added. Fails open on any internal error.
"""
import json, os, re, subprocess, sys, tempfile, time

WORDS = (
    "two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|"
    "sixteen|seventeen|eighteen|nineteen|twenty"
)
# Things a doc lists, and never a unit: `three attempts`, `30 seconds` and `100 rows` are figures.
NOUNS = (
    "kinds?|types?|steps?|items?|rules?|routes?|services?|files?|docs?|documents?|pages?|fields?|"
    "checks?|sections?|parts?|ways?|cases?|things?|reasons?|values?|options?|places?|bullets?|"
    "entries|blocks?|declarations?|commands?|effects?|states?|events?|knobs?|sources?|changes?|"
    "points?|tables?|keys?|names?|questions?|findings?|issues?|gaps?|bugs?|tickets?|tests?|"
    "layers?|flows?|graphs?|mails?|emails?|templates?|performers?|consumers?|topics?|queues?|"
    "endpoints?|paths?|calls?|reads?|writes?|hops?|stages?|phases?|scenarios?|triggers?|"
    "milestones?|criteria|goals?|exceptions?|differences?|halves|components?|packages?|repos?|"
    "apps?|modules?|functions?|methods?|classes|params?|parameters?|arguments?|headers?|columns?|"
    "constructs?|defects?|screens?|lanes?|indexes?|mappers?|roots?|syntaxes|grants?|variables?|"
    "settings?|outcomes?|codes?|errors?|messages?|records?|actions?|guards?|transitions?|"
    "definitions?|properties|features?|decisions?|lessons?|examples?|samples?|projects?|users?|"
    "operators?|teams?|deployments?|pods?|containers?|instances?|brokers?|partitions?|nodes?|"
    "edges?|lines?|words?|sentences?|paragraphs?|dates?|people|persons?|folders?|branches|"
    "pull requests?|PRs?|links?|sub-?tasks?|jobs?|runs?|workflows?|products?|policies|invoices?|"
    "payments?|orders?|customers?|partners?|accounts?|roles?|permissions?|scopes?|hooks?|"
    "skills?|agents?|sessions?|tools?|prompts?|answers?|results?|inputs?|outputs?|fixes?|"
    "workarounds?|migrations?|schemas?|models?|entities|attributes?|clients?|adapters?|"
    "handlers?|controllers?|resolvers?|stacks?|clusters?|environments?|envs?|regions?|"
    "buckets?|tables?|collections?|databases?|caches?|sweeps?|passes|rounds?|iterations?|"
    "versions?|releases?|deploys?|commits?|diffs?|reviews?|comments?|threads?|channels?|"
    "boards?|epics?|stories|blocks?"
)
# After `both` these read as verbs as often as nouns: `both state their rule`, `both run`.
VERBISH = (
    "states?|names?|calls?|reads?|writes?|runs?|changes?|points?|files?|tests?|issues?|records?|"
    "guards?|links?|hooks?|answers?|results?|fix(?:es)?|models?|pass(?:es)?|rounds?|releases?|"
    "deploys?|commits?|comments?|blocks?|orders?|samples?|dates?|questions?|triggers?|stages?|"
    "phases?|transitions?|actions?|lines?|jobs?|prompts?|tools?|keys?|tables?|hops?|settings?|"
    "flows?|screens?|scopes?|roles?|reviews?|outputs?|inputs?|workarounds?|repos?|schemas?"
)
LEAD = r"(?:(?:all|the|these|those|both|its|their|our|of)\s+)?"
ADJ = r"(?:(?:more|other|new|separate|different|independent|distinct|main|top-level|numbered|shipped|remaining|open|closed|named|dotted|further|extra|such|same|following|listed|above|below|real|known|possible|later|earlier)\s+)?"
COUNT = re.compile(
    rf"\b(?:{LEAD}(?:{WORDS})\s+{ADJ}(?:{NOUNS})\b"
    rf"|(?:all|the|these|those|its|their)\s+\d{{1,3}}\s+{ADJ}(?:{NOUNS})\b"
    rf"|both\s+{ADJ}(?!(?:{VERBISH})\b)(?:{NOUNS})\b"
    rf"|a\s+(?:pair|handful|couple)\s+of\b)",
    re.I,
)
INLINE_CODE = re.compile(r"`[^`]*`")
MD = re.compile(r"\.md$", re.I)
SKIP_PARTS = ("artifacts", "node_modules", "temp", ".git")
RECENT_S = 180


def scope_root():
    """The folder holding every workspace, so a file outside it, a memory file say, is not gated."""
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    return os.path.dirname(os.path.abspath(project)) if project else None


def skip(path):
    parts = path.replace("\\", "/").split("/")
    root = scope_root()
    outside = root is not None and not os.path.abspath(path).startswith(root + os.sep)
    return outside or not MD.search(path) or any(
        p in SKIP_PARTS or p == "draft" or p.startswith("draft-") for p in parts
    )


def hits(text, only_lines=None):
    """[(line number, offending phrase)] outside code fences and inline code."""
    out, fence = [], False
    for n, raw in enumerate(text.splitlines(), 1):
        if raw.lstrip().startswith("```"):
            fence = not fence
            continue
        if fence or (only_lines is not None and n not in only_lines):
            continue
        for m in COUNT.finditer(INLINE_CODE.sub("", raw)):
            out.append((n, m.group(0)))
    return out


RULE = (
    "Do not count the things you are about to name. Write `the routes`, not `the five routes`; "
    "`the items`, not `the 6 items`; name the kinds and let the reader count them. A number stays "
    "only when it is the fact itself, a measured or specified figure, and then it is written in "
    "digits with its unit or its source: `3 attempts`, `30 seconds`, `100 rows`, `0.5 RCU`. Same "
    "for `both`, `a pair of`, `a handful of`, and for a count in a heading or a summary line."
)
REMINDER = "Counting rule in this workspace, enforced on every markdown write. " + RULE


def refusal(path, found, how):
    shown = "; ".join(f"line {n}: `{p}`" for n, p in found[:6])
    more = "" if len(found) <= 6 else f"; and {len(found) - 6} more"
    return f"{path}: refused, it counts the things it names ({shown}{more}). {RULE} {how}"


def remind_once(session_id):
    marker = os.path.join(tempfile.gettempdir(), "claude-no-counting-%s" % re.sub(r"\W", "", session_id))
    if os.path.exists(marker):
        return
    open(marker, "w").close()
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": REMINDER}}))


def pre(data):
    ti = data.get("tool_input", {}) or {}
    path = ti.get("file_path", "")
    if skip(path):
        return 0
    written = [ti.get("content", ""), ti.get("new_string", "")]
    written += [e.get("new_string", "") for e in (ti.get("edits") or [])]
    found = [h for t in written if t for h in hits(t)]
    if found:
        how = (
            "Rewrite the phrase without the count. A pre-existing count you are not changing may "
            "stay: re-send the edit so it sits outside new_string."
        )
        print(refusal(path, found, how), file=sys.stderr)
        return 2
    remind_once(data.get("session_id", ""))
    return 0


def added_lines(path):
    """Line numbers a git diff against HEAD adds, or None when the whole file is new to git."""
    path = os.path.abspath(path)
    d = os.path.dirname(path)
    try:
        top = subprocess.run(["git", "-C", d, "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5)
        if top.returncode != 0:
            return None
        tracked = subprocess.run(["git", "-C", d, "ls-files", "--error-unmatch", path], capture_output=True, text=True, timeout=5)
        if tracked.returncode != 0:
            return None
        diff = subprocess.run(["git", "-C", d, "diff", "-U0", "HEAD", "--", path], capture_output=True, text=True, timeout=10)
    except Exception:
        return None
    lines = set()
    for m in re.finditer(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", diff.stdout, re.M):
        start, count = int(m.group(1)), int(m.group(2) or 1)
        lines.update(range(start, start + count))
    return lines


def candidates(command, cwd, project):
    """Markdown paths the command names, resolved against cwd, the project dir and every `cd` target."""
    bases = [cwd, project]
    for m in re.finditer(r"\bcd\s+([\w./~-]+)", command):
        bases.append(os.path.join(cwd, os.path.expanduser(m.group(1))))
    seen, out = set(), []
    for tok in re.findall(r"[\w./~-]+\.md\b", command):
        for base in bases:
            p = os.path.abspath(os.path.join(base, os.path.expanduser(tok)))
            if p in seen or skip(p) or not os.path.isfile(p):
                continue
            if time.time() - os.path.getmtime(p) > RECENT_S:
                continue
            seen.add(p)
            out.append(p)
    return out


def post(data):
    ti = data.get("tool_input", {}) or {}
    command = ti.get("command", "") or ""
    if ".md" not in command:
        return 0
    cwd = data.get("cwd") or os.getcwd()
    project = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    reasons = []
    for p in candidates(command, cwd, project):
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        found = hits(text, added_lines(p))
        if found:
            reasons.append(refusal(os.path.relpath(p, project), found, "Fix those lines now, before anything else."))
    if reasons:
        print(json.dumps({"decision": "block", "reason": " ".join(reasons)}))
    return 0


def main():
    data = json.load(sys.stdin)
    event = data.get("hook_event_name", "")
    if event == "PostToolUse" or data.get("tool_name") == "Bash":
        return post(data)
    return pre(data)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
