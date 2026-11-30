#!/usr/bin/env -S uv run --script
"""Guard for the Plain English rule "do not count the things you are about to name".

One scanner, three surfaces. PreToolUse refuses a markdown write or a code-comment write that counts
named things, and text about to leave the machine (Jira, Confluence, Slack, a `gh` PR or issue body).
PostToolUse on Bash re-reads every markdown or code file the command touched and blocks on the lines it
added. States the rule once per session. Fails open on any internal error.
"""

import json, os, re, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import CODE, added_lines, command_started, generated, comment_text, in_scope, touched  # noqa: E402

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
SKIP_PARTS = ("artifacts", "node_modules", "temp", ".git", "dist", "build", "vendor")
# Outbound tools and the input fields that carry prose a reader sees.
OUTBOUND = re.compile(
    r"(createJiraIssue|editJiraIssue|addOrEditJiraIssueComment|createConfluenceContent|updateConfluenceContent|executeWrite|slack_send_message|slack_schedule_message|slack_send_message_draft)$"
)
PROSE_KEYS = {"summary", "description", "body", "commentBody", "text", "message", "title", "fields", "inputs"}
GH_WRITE = re.compile(r"\bgh\s+(pr|issue)\s+(create|edit|comment|review)\b")


def skip(path):
    parts = path.replace("\\", "/").split("/")
    return (
        not in_scope(path)
        or not (MD.search(path) or CODE.search(path))
        or any(p in SKIP_PARTS or p == "draft" or p.startswith("draft-") for p in parts)
    )


def scanned(path, text):
    """What the rule reads in a file: all of a markdown file, only the comments of a code file."""
    return text if MD.search(path) else comment_text(text, path)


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
    "for `both`, `a pair of`, `a handful of`, and for a count in a heading or a summary line. A code "
    "before a noun, such as a status code, goes in backticks so it is not read as a count: the `404` route."
)
REMINDER = (
    "Counting rule in this workspace, enforced on markdown, code comments and every text sent to Jira, Confluence, Slack or a PR, Bash writes included. "
    + RULE
)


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


def prose(value):
    """Every string inside a tool input value, flattened."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from prose(v)
    elif isinstance(value, list):
        for v in value:
            yield from prose(v)


def outbound(data):
    """Refuse text about to leave the machine before it is sent: nothing posted can be fixed quietly."""
    ti = data.get("tool_input", {}) or {}
    if data.get("tool_name") == "Bash":
        command = ti.get("command", "") or ""
        if not GH_WRITE.search(command):
            return 0
        texts = [m.group(2) for m in re.finditer(r"--(?:body|title)\s+(['\"])(.*?)\1", command, re.S)]
        for m in re.finditer(r"--body-file\s+([^\s;&|]+)", command):
            try:
                texts.append(open(os.path.expanduser(m.group(1)), encoding="utf-8", errors="replace").read())
            except OSError:
                pass
        where = "the gh command"
    else:
        texts = [t for k, v in ti.items() if k in PROSE_KEYS for t in prose(v)]
        where = data.get("tool_name", "").split("__")[-1]
    found = [h for t in texts for h in hits(t)]
    if found:
        print(refusal(where, found, "Rewrite the text without the count, then send it."), file=sys.stderr)
        return 2
    return 0


def pre(data):
    name = data.get("tool_name", "")
    if name == "Bash" or OUTBOUND.search(name):
        return outbound(data)
    ti = data.get("tool_input", {}) or {}
    path = ti.get("file_path", "")
    if skip(path):
        return 0
    written = [ti.get("content", ""), ti.get("new_string", "")]
    written += [e.get("new_string", "") for e in (ti.get("edits") or [])]
    found = [h for t in written if t for h in hits(scanned(path, t))]
    if found:
        how = (
            "Rewrite the phrase without the count. A pre-existing count you are not changing may "
            "stay: re-send the edit so it sits outside new_string."
        )
        print(refusal(path, found, how), file=sys.stderr)
        return 2
    remind_once(data.get("session_id", ""))
    return 0


def post(data):
    ti = data.get("tool_input", {}) or {}
    command = ti.get("command", "") or ""
    cwd = data.get("cwd") or os.getcwd()
    project = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    reasons = []
    for p in touched(command, cwd, project, re.compile(r"\.md$|" + CODE.pattern), skip, command_started(data)):
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if generated(p, text):
            continue
        found = hits(scanned(p, text), added_lines(p))
        if found:
            reasons.append(refusal(os.path.relpath(p, project), found, "Fix those lines now, before anything else."))
    if reasons:
        print(json.dumps({"decision": "block", "reason": " ".join(reasons)}))
    return 0


def main():
    data = json.load(sys.stdin)
    if data.get("hook_event_name") == "PostToolUse":
        return post(data)
    return pre(data)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
