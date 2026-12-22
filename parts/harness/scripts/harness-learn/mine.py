#!/usr/bin/env -S uv run --script
"""Mine this workspace's Claude Code transcripts for what the user keeps asking, correcting and hitting.

mine.py prompts [N]            every real user prompt of the last N sessions (default 100), one line each
mine.py context <regex> [N]    each prompt matching regex, the commands that followed, and the final reply
mine.py hits [N] [name=regex]  tool results that tripped a hook, a commit check or a permission gate
mine.py setup [N]              what the setup costs: first-request and peak context, effort and model share, per-turn hook text
mine.py listing [N]            the newest session's skill listing (names that lost their description) and instruction files
mine.py triggers [N] skill=re  per skill, the sessions where it loaded before the first tool call matching re
mine.py gates [N]              hook refusals per hook, per 100 requests by context, and how often the refused call came back unchanged
mine.py rules [floor]          pairs of rule lines across CLAUDE.md, its imports, .claude docs, skills, agents and memory that share most wording (floor 0.5)
mine.py use [N]                every piece the parts on bring, read from Handbook in both scopes: size, sessions that used it, commits in 30 days
"""

import collections, glob, itertools, json, os, re, subprocess, sys, time

sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "hook-kit", "hooks"))
from _common import unheredoc  # noqa: E402

HITS = {
    "hook refusal": r"hook (?:error|blocking error)",
    "counting": r"counts the things it names",
    "comment cap": r"refused — (?:line \d+: )?a comment (?:block|line)",
    "git guard": r"Refused(?: commit message)?:",
    "commitlint": r"✖\s+(?:subject|type|header|scope|body)",
    "prettier": r"Code style issues found",
    "classifier": r"denied by the Claude Code auto mode classifier\. Reason: \[[^\]]+\]",
    "user rejected": r"doesn't want to proceed",
}
TOOL_OUTPUT = {"commitlint", "prettier"}  # checks printed by a command that may still exit 0
NOISE = re.compile(
    r"^\s*<(task-notification|bash-|local-command|command-|system-reminder)|^\s*(Base directory for this skill|This session is being continued|\[Request interrupted|Caveat:)"
)
# dollars per million input tokens and the cache read's share of it, per model family, for a cost index
PRICE = {"fable": (8, 0.025), "opus": (4, 0.05), "sonnet": (2, 0.05), "haiku": (0.1, 0.1)}
COMMAND = re.compile(r"<command-name>/?([\w:-]+)</command-name>")
TOOL_HOOK = re.compile(r"(PreToolUse|PostToolUse):\w+ hook error: \[([^\n]*?)\]:")
HOOK_FILE = re.compile(r"(\.?[\w-][\w.-]*\.(?:py|sh|mjs|cjs|js|ts))(?![\w/~-]|\.\w)")
LISTED = re.compile(r"^- ((?:[\w./-]+:)?[\w./-]+)(?: \([^)\n]*\))?(:?)", re.M)
NAMED_FILE = re.compile(r"[\w./$~-]+\.\w+(?![\w/$~-])|[\w.$~-]*/[\w./$~-]*\w(?![\w/$~-]|\.[\w/$~-])")
PROJECT_DIR = re.compile(r"\$\{?CLAUDE_PROJECT_DIR\}?")
ASSIGN = re.compile(r"(?:^|[\s;&(])([A-Za-z_]\w*)=([^\s;&)]+)")
CD_OR_FILE = re.compile(r"(?:^|[\s;&(])cd\s+([^\s;&)]+)|(" + NAMED_FILE.pattern + ")")
CODE_EXT = (".py", ".sh", ".mjs", ".js")
HOOK_SAID = re.compile(r"(?:Pre|Post)ToolUse:\w+ hook (?:blocking )?error: ([^\[\\\"]{24})")


def project_dirs():
    """This workspace's project folder in every Claude account (~/.claude, ~/.claude-<account>)."""
    slug = re.sub(r"[/.]", "-", os.getcwd())
    homes = [
        os.path.expanduser("~/.claude"),
        *glob.glob(os.path.expanduser("~/.claude-*")),
        os.environ.get("CLAUDE_CONFIG_DIR", ""),
    ]
    return [os.path.join(h, "projects", slug) for h in homes if h]


def headless(path):
    """A `claude -p` session, such as a trigger or proof run."""
    for i, line in enumerate(open(path, encoding="utf-8", errors="replace")):
        if '"entrypoint"' in line:
            return '"entrypoint":"sdk-cli"' in line
        if i > 50:
            return False
    return False


def sessions(n, probes=False):
    """The workspace's transcripts from every Claude account, newest first; headless runs only when `probes`."""
    found = {os.path.realpath(p) for d in project_dirs() for p in glob.glob(os.path.join(d, "*.jsonl"))}
    files = sorted(found, key=os.path.getmtime, reverse=True)
    me = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if me:
        files = [f for f in files if os.path.basename(f) != me + ".jsonl"]
    else:
        files = files[1:]  # the newest is this session
    return list(itertools.islice((f for f in files if probes or not headless(f)), n))


def rows(path):
    for line in open(path, encoding="utf-8", errors="replace"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") in ("user", "assistant") and isinstance(d.get("message"), dict):
            yield d


def records(path):
    for line in open(path, encoding="utf-8", errors="replace"):
        try:
            yield json.loads(line)
        except ValueError:
            continue


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p / 100 * len(xs)))] if xs else 0


def ctx(u):
    return u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0)


def requests(path):
    """Each model request once, in order, as (model, final usage, effort of the api-request before it)."""
    final, order, effort = {}, [], "unlogged"
    for d in records(path):
        m = d.get("message")
        if d.get("type") == "api-request":
            effort = ((d.get("params") or {}).get("output_config") or {}).get("effort") or "unset"
        elif d.get("type") == "assistant" and isinstance(m, dict) and m.get("id"):
            if m["id"] not in final:
                order.append(m["id"])
                final[m["id"]] = [m.get("model") or "", {}, effort]
            final[m["id"]][1] = m.get("usage") or {}
    return [tuple(final[i]) for i in order]


def text(content, kind="text"):
    if isinstance(content, str):
        return content if kind == "text" else ""
    out = []
    for x in content or []:
        if x.get("type") == kind == "text":
            out.append(x.get("text", ""))
        elif x.get("type") == kind == "tool_result":
            out.append(json.dumps(x.get("content"), ensure_ascii=False))
    return " ".join(out)


def prompt(d):
    if d["type"] != "user" or d.get("isMeta") or d.get("isCompactSummary"):
        return None
    t = re.sub(r"<pasted_content[^>]*>[\s\S]*?</pasted_content[^>]*>", "[PASTE]", text(d["message"]["content"]))
    t = " ".join(t.split())
    return None if not t or NOISE.search(t) else t


def cmd_prompts(n):
    for f in sessions(n):
        print("===", os.path.basename(f)[:8])
        for d in rows(f):
            p = prompt(d)
            if p:
                print(p[:500])


def cmd_context(pattern, n):
    pat = re.compile(pattern, re.I)
    for f in sessions(n):
        rs = list(rows(f))
        for i, d in enumerate(rs):
            p = prompt(d)
            if not p or not pat.search(p):
                continue
            tools, last = [], ""
            for d2 in rs[i + 1 :]:
                if prompt(d2):
                    break
                c = d2["message"]["content"]
                if d2["type"] == "assistant" and isinstance(c, list):
                    tools += [
                        str(
                            (x.get("input") or {}).get("command")
                            or (x.get("input") or {}).get("skill")
                            or x.get("name")
                        )[:140]
                        for x in c
                        if x.get("type") == "tool_use"
                    ]
                    last = text(c) or last
            print("#####", os.path.basename(f)[:8], "USER:", p[:200])
            print("  TOOLS:", " | ".join(tools)[:800])
            print("  FINAL:", " ".join(last.split())[:700])


def cmd_hits(n, extra):
    pats = dict(HITS, **extra)
    count, where, sample = collections.Counter(), collections.defaultdict(set), {}
    for f in sessions(n):
        for d in rows(f):
            if d["type"] != "user":
                continue
            content = d["message"]["content"]
            t = text(content, "tool_result")
            # a refusal quoted back by a Read or a grep is not one; a real refusal is an error result
            refused = text(
                [x for x in content if x.get("is_error")] if isinstance(content, list) else [], "tool_result"
            )
            for k, p in pats.items():
                m = re.search(p, t if k in TOOL_OUTPUT else refused)
                if m:
                    count[k] += 1
                    where[k].add(os.path.basename(f)[:8])
                    sample.setdefault(k, t[max(0, m.start() - 160) : m.end() + 160])
    for k, v in count.most_common():
        print(f"{k}: {v} hits in {len(where[k])} sessions")
        print("   e.g.", " ".join(sample[k].split())[:300])


def cmd_setup(n):
    first, peak, ups = [], [], []
    by = {"effort": collections.Counter(), "model": collections.Counter()}
    count, total = collections.Counter(), 0
    for f in sessions(n):
        reqs = requests(f)
        if not reqs:
            continue
        count["sessions"] += 1
        count["requests"] += len(reqs)
        first.append(ctx(reqs[0][1]))
        peak.append(max(ctx(u) for _, u, _ in reqs))
        for model, u, effort in reqs:
            price, cache_read = next((v for k, v in PRICE.items() if k in model), PRICE["opus"])
            c = price * (
                u.get("input_tokens", 0)
                + 1.25 * u.get("cache_creation_input_tokens", 0)
                + cache_read * u.get("cache_read_input_tokens", 0)
                + 5 * u.get("output_tokens", 0)
            )
            total += c
            by["effort"][effort] += c
            by["model"][next((k for k in PRICE if k in model), model or "?")] += c
        for d in records(f):
            a = d.get("attachment") or {}
            if a.get("type") == "hook_additional_context" and a.get("hookEvent") == "UserPromptSubmit":
                ups.append(sum(len(x) for x in a.get("content") or []))
            count["style reminders"] += a.get("type") == "output_style"
            count["compactions"] += d.get("subtype") == "compact_boundary"
    if not count["sessions"]:
        return print("no session with a model request")
    print(f"sessions: {count['sessions']}, requests: {count['requests']}, compactions: {count['compactions']}")
    print(f"first request: median {pct(first, 50)} tokens, p90 {pct(first, 90)}")
    print(
        f"peak context: median {pct(peak, 50)} tokens, p90 {pct(peak, 90)}, "
        + ", ".join(f"above {k // 1000}k {100 * sum(x > k for x in peak) / len(peak):.0f}%" for k in (200_000, 400_000))
    )
    for k, c in by.items():
        print(f"{k}, share of cost: " + ", ".join(f"{e} {100 * v / total:.0f}%" for e, v in c.most_common()))
    print(
        f"UserPromptSubmit text: {len(ups)} injections, median {pct(ups, 50)} chars; output-style reminders: {count['style reminders']}"
    )


def cmd_listing(n):
    for f in sessions(n, probes=True):
        listing, files = None, []
        for d in records(f):
            a = d.get("attachment") or {}
            if a.get("type") == "skill_listing" and listing is None:
                listing = a.get("content", "")
            elif a.get("type") == "instructions" and not files:
                files = [(x.get("path"), len(x.get("content", ""))) for x in a.get("files", [])]
        if listing is None:
            continue
        entries = LISTED.findall(listing)
        print(f"{os.path.basename(f)[:8]}: skill listing {len(listing)} chars, {len(entries)} entries")
        print("name only: " + (", ".join(name for name, colon in entries if not colon) or "none"))
        print("instructions: " + ", ".join(f"{p} ({c} chars)" for p, c in files))
        return
    print("no session with a skill listing")


def cmd_triggers(n, pairs):
    held, seen = collections.Counter(), collections.Counter()
    for f in sessions(n):
        loaded, done = set(), set()
        for d in rows(f):
            c = d["message"]["content"]
            if d["type"] == "user":
                loaded.update(COMMAND.findall(c if isinstance(c, str) else json.dumps(c)))
                continue
            for x in c if isinstance(c, list) else []:
                if x.get("type") != "tool_use":
                    continue
                if x.get("name") == "Skill":
                    loaded.add((x.get("input") or {}).get("skill", ""))
                    continue
                call = x.get("name", "") + " " + json.dumps(x.get("input"), ensure_ascii=False)
                for skill, pat in pairs.items():
                    if skill not in done and re.search(pat, call):
                        done.add(skill)
                        seen[skill] += 1
                        held[skill] += skill in loaded
    for skill in pairs:
        print(f"{skill}: loaded first in {held[skill]} of {seen[skill]} sessions")


def blocking_hook(a):
    """The script behind a blocking error: read from its command, since the message can name the refused file."""
    e = a.get("blockingError")
    return hook_name(str(e.get("command") or e) if isinstance(e, dict) else json.dumps(e))


def mcp_server(tool):
    """The server of an mcp__<server>__<tool> name, cut at the last __ since a spelled server name may end in _."""
    return tool[5:].rsplit("__", 1)[0]


def hook_name(command):
    """The script a hook command runs: the last code file it names, else the last path's base name, an executable."""
    found = HOOK_FILE.findall(command) or [
        os.path.basename(p) for p in re.findall(r"[\w.${}~-]*/[\w./-]*\w(?![\w./~-])", command)
    ]
    return found[-1] if found else "?"


def cmd_gates(n):
    buckets = (100_000, 200_000, 400_000, 10**9)
    reqs, refused, repeated = collections.Counter(), collections.Counter(), collections.Counter()
    by_ctx = collections.Counter()
    for f in sessions(n):
        seen, inputs, pending, last = set(), {}, None, 0
        for d in records(f):
            a, m = d.get("attachment") or {}, d.get("message")
            if a.get("type") == "hook_blocking_error":
                refused[f"{a.get('hookEvent')}:{blocking_hook(a)}"] += 1
                by_ctx[next(b for b in buckets if last <= b)] += 1
            if not isinstance(m, dict):
                continue
            if d.get("type") == "user" and isinstance(m.get("content"), list):
                for x in m["content"]:
                    hit = TOOL_HOOK.search(text([x], "tool_result")) if x.get("type") == "tool_result" else None
                    if hit:
                        key = f"{hit.group(1)}:{hook_name(hit.group(2))}"
                        refused[key] += 1
                        by_ctx[next(b for b in buckets if last <= b)] += 1
                        if hit.group(1) == "PreToolUse":
                            pending = (key, inputs.get(x.get("tool_use_id")))
            elif d.get("type") == "assistant":
                last = ctx(m.get("usage") or {}) or last
                if m.get("id") not in seen:
                    seen.add(m.get("id"))
                    reqs[next(b for b in buckets if last <= b)] += 1
                for x in m.get("content") or []:
                    if x.get("type") == "tool_use":
                        call = json.dumps(x.get("input"), sort_keys=True)
                        if pending:
                            repeated[pending[0]] += call == pending[1]
                            pending = None
                        inputs[x.get("id")] = call
    names = {100_000: "<=100k", 200_000: "<=200k", 400_000: "<=400k", 10**9: ">400k"}
    print(
        "refusals per 100 requests, by context at the time: "
        + ", ".join(f"{names[b]} {100 * by_ctx[b] / reqs[b]:.1f}" for b in buckets if reqs[b])
    )
    for k, v in refused.most_common():
        tail = f", next call the refused call unchanged {repeated[k]}" if k.startswith("PreToolUse") else ""
        print(f"{k:<40}{v:>4} refusals{tail}")


def frontmatter(path):
    """A minimal parser for the top `---` block: plain, quoted and block-scalar values."""
    lines = open(path, encoding="utf-8").read().split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    meta, key = {}, None
    for line in lines[1:]:
        if line.strip() == "---":
            break
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m:
            key, v = m.group(1), m.group(2).strip()
            if v[:1] in "|>" and v.rstrip("+-") in ("|", ">"):
                meta[key] = ""
            elif v[:1] == "'" and v.endswith("'") and len(v) > 1:
                meta[key] = v[1:-1].replace("''", "'")
            elif v[:1] == '"' and v.endswith('"') and len(v) > 1:
                meta[key] = json.loads(v) if "\\" in v else v[1:-1]
            else:
                meta[key] = v
        elif key and line.startswith((" ", "\t")):
            meta[key] = (meta[key] + " " + line.strip()).strip()
    return meta


STOP = set(
    "the a an and or but for nor not never no of to in on at by with from into onto as is are was were be been it its this that "
    "these those than then there their them they you your yours we our us his her he she do does did done can could will would "
    "shall should may might must have has had each every any all some one only also just when where which who whom whose what "
    "while after before since so if else until about over under out up down own same other such very more most".split()
)


def read(path):
    try:
        return open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return None


def imports(path, depth=5):
    """The files path pulls in with @path, followed the way Claude Code does: anywhere outside code, 5 hops deep."""
    text = re.sub(r"```.*?```|`[^`\n]*`", "", read(path) or "", flags=re.S)
    for m in re.findall(r"(?:^|\s)@([^\s`]+)", text):
        p = os.path.normpath(os.path.expanduser(m) if m.startswith("~") else os.path.join(os.path.dirname(path), m))
        if os.path.isfile(p):
            yield p
            if depth > 1:
                yield from imports(p, depth - 1)


def rule_files():
    """Every file an agent reads rules from here: CLAUDE.md and its imports, .claude docs and rules, the parts' docs, skills and agents, memory."""
    paths = [p for p in ("CLAUDE.md", "AGENTS.md") if os.path.exists(p)]
    paths += [i for p in list(paths) for i in imports(p)]
    for pat in (
        ".claude/docs/**/*.md",
        ".claude/rules/**/*.md",
        os.path.expanduser("~/.claude/rules/**/*.md"),
        os.path.expanduser("~/.claude/parts/*/docs/**/*.md"),
        ".claude/parts/*/docs/**/*.md",
        ".claude/skills/*/SKILL.md",
        ".claude/skills/*/references/*.md",
        ".claude/agents/*.md",
    ):
        paths += sorted(glob.glob(pat, recursive=True))
    # a docs subfolder with its own README is a topic's product docs, not rules
    topics = tuple(
        os.path.dirname(r) + "/"
        for r in glob.glob(".claude/docs/*/README.md")
        + glob.glob(".claude/parts/*/docs/*/README.md")
        + glob.glob(os.path.expanduser("~/.claude/parts/*/docs/*/README.md"))
    )
    paths = [p for p in paths if not p.startswith(topics)] if topics else paths
    for d in project_dirs():
        paths += sorted(p for p in glob.glob(os.path.join(d, "memory", "*.md")) if os.path.basename(p) != "MEMORY.md")
    seen, out = set(), []
    for p in paths:
        if os.path.isfile(p) and os.path.realpath(p) not in seen:
            seen.add(os.path.realpath(p))
            out.append(p)
    return out


def rule_units(path):
    """(line, text, content-word bigrams) for each rule line, outside frontmatter, code fences, headings and table rulers."""
    lines, fence, start = (read(path) or "").split("\n"), False, 0
    if lines[0].strip() == "---":
        start = next((i + 1 for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
    for i in range(start, len(lines)):
        s = lines[i].strip()
        if s.startswith("```"):
            fence = not fence
            continue
        if fence or not s or s.startswith("#") or re.fullmatch(r"[|:\- ]+", s):
            continue
        words = [re.sub(r"(?<=\w{4})(ing|ed|es|s)$", "", w) for w in re.findall(r"[a-z][a-z'-]+", s.lower())]
        words = [w for w in words if len(w) > 2 and w not in STOP]
        if len(words) >= 6:
            yield i + 1, s, set(zip(words, words[1:]))


def cmd_rules(floor):
    """Pairs of rule lines that share most of their wording: a rule said twice, in one file or across files."""
    home = os.path.realpath(os.path.expanduser("~"))

    def show(p):
        r, real = os.path.relpath(p), os.path.realpath(p)
        if not r.startswith("../.."):
            return r
        return "~" + real[len(home) :] if real.startswith(home + "/") else real

    units = [(show(p), *u) for p in rule_files() for u in rule_units(p)]
    index = collections.defaultdict(list)
    for k, u in enumerate(units):
        for b in u[3]:
            index[b].append(k)
    shared = collections.Counter()
    for ks in index.values():
        if len(ks) <= 30:  # a bigram in many rules is boilerplate, not a sign of a repeat
            for x in range(len(ks)):
                for y in range(x + 1, len(ks)):
                    shared[ks[x], ks[y]] += 1
    pairs = []
    for (x, y), n in shared.items():
        score = n / min(len(units[x][3]), len(units[y][3]))
        if n >= 3 and score >= floor:
            pairs.append((score, units[x], units[y]))
    for score, a, b in sorted(pairs, key=lambda t: -t[0]):
        print(f"{score:.2f} {a[0]}:{a[1]} {b[0]}:{b[1]}\n  {a[2][:160]}\n  {b[2][:160]}")
    print(f"{len(pairs)} pairs over {len(units)} rule lines at score >= {floor}", file=sys.stderr)


def first_sentence(s):
    s = " ".join((s or "").split())
    m = re.match(r"(.+?[.!?])(?:\s|$)", s)
    return (m.group(1) if m else s)[:160]


def purpose(path):
    """A script's first docstring or comment sentence, a doc's first heading."""
    t = read(path) or ""
    if path.endswith(".md"):
        m = re.search(r"^#\s+(.+)$", t, re.M)
        return m.group(1).strip() if m else ""
    m = re.search(r'"""(.+?)(?:"""|\n\n)', t, re.S) or re.search(r"^\s*(?:#(?!!)|//)\s*(.+)$", t, re.M)
    return first_sentence(m.group(1)) if m else ""


def skill_purpose(meta):
    by_hand = "user-invoked: " if meta.get("disable-model-invocation") == "true" else ""
    return by_hand + first_sentence(meta.get("description"))


def handbook(*args, must=False):
    try:
        r = subprocess.run(["handbook", *args, "--json"], capture_output=True, text=True)
    except FileNotFoundError:
        sys.exit("handbook is not on the PATH")
    if r.returncode and must:
        sys.exit(f"handbook {' '.join(args)}: {r.stderr.strip()}")
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else {}


RUN = {}  # a bin program's name, a link's included, to the name of the file it runs
# a word that runs the next one: the options of its own that take a value, and the words it takes before it
PREFIX = {w: () for w in ("do", "then", "else", "elif", "if", "while", "until", "!", "{", "command", "nohup", "time")}
PREFIX |= {
    "exec": ("-a",),
    "env": ("-u", "-S", "-C", "-P", "-L", "-U", "--unset", "--split-string", "--chdir"),
    "sudo": (
        "-u",
        "-g",
        "-h",
        "-p",
        "-U",
        "-C",
        "-D",
        "-r",
        "-t",
        "-T",
        "--user",
        "--group",
        "--host",
        "--prompt",
        "--chdir",
        "--close-from",
        "--role",
        "--type",
        "--command-timeout",
        "--other-user",
        "-R",
        "--chroot",
    ),
    "xargs": (
        "-n",
        "-I",
        "-L",
        "-P",
        "-s",
        "-E",
        "-d",
        "-a",
        "-J",
        "-R",
        "-S",
        "--max-args",
        "--max-procs",
        "--arg-file",
        "--max-chars",
        "--delimiter",
    ),
    "timeout": ("-s", "-k", "--signal", "--kill-after", 1),
    "nice": ("-n", "--adjustment"),
    "stdbuf": ("-i", "-o", "-e", "--input", "--output", "--error"),
}


def handbook_parts():
    """(kind, name, path, use key, purpose) for every piece the parts on bring, read from Handbook in both scopes."""
    out, shells = [], set()

    def add(kind, name, path, what, read_at=None, key=None):
        key = key or (("file", os.path.realpath(read_at or path)) if kind in ("script", "doc") else (kind, name))
        out.append((kind, name, path, key, what))

    def scripts(folder, label):
        for d, dirs, files in os.walk(folder):
            dirs[:] = [x for x in dirs if x not in ("node_modules", "tests", "__pycache__")]
            for b in sorted(f for f in files if f.endswith(CODE_EXT) and not f.startswith(("test_", "test-", "_"))):
                add("script", f"{label}/{b}", os.path.join(d, b), purpose(os.path.join(d, b)))

    for scope, home in (([], ".claude"), (["--user"], os.path.expanduser("~/.claude"))):
        rules = os.path.join(home, "rules")
        for part in (p["name"] for p in handbook(*scope, "list", must=True) or [] if p["on"]):
            show, tag = handbook(*scope, "show", part), f"{part} (user)" if scope else part
            if not show:
                print(f"handbook show {tag} failed: run handbook check", file=sys.stderr)
                continue
            d = show["dir"]
            for a in show["adds"]:
                s = a["surface"]
                v = [
                    os.path.expanduser(os.path.expandvars(PROJECT_DIR.sub(os.getcwd(), re.sub("[\"']", "", x))))
                    for x in a["value"].split()
                ]
                # the file each surface brings: a hook's script, the last word of a program
                word = (
                    a.get("script")
                    if s == "hook"
                    else v[-1]
                    if s == "program"
                    else v[0]
                    if s in ("skill", "slash_command", "agent", "rule", "docs", "bin")
                    else None
                )
                if word and not os.path.exists(os.path.join(d, word)):
                    print(f"{tag}: {word} is missing: run handbook check", file=sys.stderr)
                elif s == "skill":
                    # a skill folder of references only, which a workspace's own router reads, has no SKILL.md
                    p = os.path.join(d, v[0], "SKILL.md")
                    live = os.path.join(home, "skills", os.path.basename(v[0]), "SKILL.md")
                    # a skill another part overrides is not what sessions load, nor are its scripts
                    if not (os.path.exists(live) and os.path.realpath(live) != os.path.realpath(p)):
                        if os.path.isfile(p):
                            meta = frontmatter(p) or {}
                            add("skill", meta.get("name") or os.path.basename(v[0]), p, skill_purpose(meta))
                        scripts(os.path.join(d, v[0], "scripts"), os.path.basename(v[0]))
                elif s == "slash_command":
                    add(
                        "skill",
                        os.path.basename(v[0])[:-3],
                        os.path.join(d, v[0]),
                        skill_purpose(frontmatter(os.path.join(d, v[0])) or {}),
                    )
                elif s == "agent":
                    meta = frontmatter(os.path.join(d, v[0])) or {}
                    add(
                        "agent",
                        meta.get("name") or os.path.basename(v[0])[:-3],
                        os.path.join(d, v[0]),
                        first_sentence(meta.get("description")),
                    )
                elif s == "hook":
                    if word:
                        f = os.path.join(d, word)
                        add("hook", os.path.basename(f), f, purpose(f))
                    else:
                        # what a bare command runs is a guess, so handbook adopt's half-done hook waits for its script
                        print(
                            f"{tag}: hook `{a['value']}` has no script, so its use is not measured: give its [[hook]] a script",
                            file=sys.stderr,
                        )
                elif s == "bin":
                    folder = os.path.join(d, v[0])
                    for b in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
                        f = os.path.join(folder, b)
                        if os.path.isfile(f):
                            RUN[b] = os.path.basename(os.path.realpath(f))
                            add("script", f"{part}/{v[0]}/{b}", f, purpose(f), key=("run", RUN[b]))
                elif s == "program":
                    add(
                        "script",
                        f"{part}/{os.path.basename(v[-1])}",
                        os.path.join(d, v[-1]),
                        purpose(os.path.join(d, v[-1])),
                        key=("run", v[0]),
                    )
                elif s == "mcp":
                    # spelled as Claude Code writes the server into its tool names
                    name = re.sub(r"[^\w-]", "_", a["value"], flags=re.ASCII)
                    add("mcp", name, None, "", key=("mcp", name))
                elif s == "shell":
                    shells.add(os.path.realpath(os.path.join(d, v[-1])))
                elif s in ("rule", "docs"):
                    # Handbook copies a rule, so a session reads the copy
                    copy = os.path.join(rules, "handbook", part, v[0]) if s == "rule" else None
                    top = os.path.join(d, v[0])
                    found = (
                        sorted(f for f in glob.glob(os.path.join(top, "**", "*"), recursive=True) if os.path.isfile(f))
                        if os.path.isdir(top)
                        else [top]
                    )
                    for f in found:
                        at = os.path.relpath(f, d)
                        add("doc", f"{part}/{at}", f, purpose(f), copy if copy and os.path.isfile(copy) else None)
            scripts(os.path.join(d, "scripts"), part)
    # a wired script under scripts/ is a hook, a program counts by its runs, and a shell file only the person's shell loads
    counted = shells | {os.path.realpath(x[2]) for x in out if x[0] == "hook" or x[3][0] == "run"}
    seen = set()
    return [
        x
        for x in out
        if not (
            x[0] == "script"
            and x[3][0] == "file"
            and os.path.realpath(x[2]) in counted
            or x[3] in seen
            or seen.add(x[3])
        )
    ]


def strings(x):
    if isinstance(x, str):
        yield x
    for v in x.values() if isinstance(x, dict) else x if isinstance(x, list) else []:
        yield from strings(v)


def named_files(tool_input):
    """The file names a tool call holds, read through the variables and the `cd` its own command sets."""
    s = "\n".join(strings(tool_input)).replace('"', "").replace("'", "")
    env = {}
    for var, value in ASSIGN.findall(s):
        env[var] = re.sub(r"\$\{?(\w+)\}?", lambda m: env.get(m.group(1), m.group(0)), value)
    s = re.sub(r"\$\{?(\w+)\}?", lambda m: env.get(m.group(1), m.group(0)), s)
    out, cwd = [], ""
    for folder, name in CD_OR_FILE.findall(
        re.sub(r"\$\(dirname ([^)\s]+)\)", lambda m: os.path.dirname(m.group(1)), s)
    ):
        if folder:
            cwd = os.path.join(cwd, folder)
        else:
            out.append(name if name.startswith(("/", "~", "$")) else os.path.join(cwd, name))
    return out


def session_uses(path):
    """What one transcript used, as (kind, name) keys with each file name a call held, and its loaded MCP tools."""
    used, tools = set(), set()
    for d in records(path):
        a, m = d.get("attachment") or {}, d.get("message")
        if a.get("type") == "deferred_tools_delta":
            tools.update(x for x in a.get("addedNames") or [] if x.startswith("mcp__"))
        elif a.get("type") == "hook_blocking_error":
            used.add(("hook", blocking_hook(a)))
        elif a.get("type") == "hook_success" and a.get("stdout"):
            used.add(("hook", hook_name(str(a.get("command")))))
        elif a.get("type") == "nested_memory":
            used.add(("named", str(a.get("path"))))
        elif a.get("type") == "instructions":
            used.update(("named", str(x.get("path"))) for x in a.get("files") or [])
        if not isinstance(m, dict):
            continue
        c = m.get("content")
        if d.get("type") == "user":
            # only what the user typed and what a hook refused: a result that quotes either is not a use
            refused = text([x for x in c if x.get("is_error")] if isinstance(c, list) else [], "tool_result")
            used.update(("skill", name.split(":")[-1]) for name in COMMAND.findall(text(c)))
            used.update(("hook", hook_name(hit.group(2))) for hit in TOOL_HOOK.finditer(refused))
            used.update(("said", said) for said in HOOK_SAID.findall(refused))
            continue
        for x in c if isinstance(c, list) else []:
            if x.get("type") != "tool_use":
                continue
            i, name = x.get("input") or {}, x.get("name") or ""
            if name == "Skill":
                used.add(("skill", str(i.get("skill")).split(":")[-1]))
            elif name == "Agent":
                used.add(("agent", i.get("subagent_type")))
            elif name.startswith("mcp__"):
                tools.add(name)
                used.add(("mcp", mcp_server(name)))
            used.update(("named", f) for f in named_files(i))
            if name == "Bash":
                used.update(("run", RUN.get(w, w)) for w in ran(str(i.get("command") or "")))
    return used, tools


def balanced(s):
    """Whether no `)` in s closes a `(` before it: `$((a) && (b))` holds two subshells, `$((1 + (2)))` sums."""
    depth = 0
    for c in s:
        depth += {"(": 1, ")": -1}.get(c, 0)
        if depth < 0:
            return False
    return True


def simple_commands(s):
    """The word lists of the simple commands in s, quotes taken off, and the text each $(…) or `…` in it runs."""
    cmds, inner, words, word, quote, skip, i = [], [], [], None, "", False, 0

    def end():
        nonlocal word, skip
        if word is not None and not skip:
            words.append(word)
        skip = skip and word is None
        word = None

    while i < len(s):
        c = s[i]
        if quote == "'" and c != "'":
            word += c
        elif c == "#" and not quote and word is None:
            i = s.find("\n", i) if "\n" in s[i:] else len(s)
            continue
        elif s.startswith("\\\n", i) and quote != "'":
            i += 2
            continue
        elif c == "\\" and quote != "'":
            word, i = (word or "") + s[i + 1 : i + 2], i + 1
        elif s.startswith("$'", i) and not quote:
            k = i + 2
            while k < len(s) and s[k] != "'":
                k += 2 if s[k] == "\\" else 1
            word, i = (word or "") + s[i + 2 : k], k + 1
            continue
        elif s.startswith("$(", i) or c == "`" or s.startswith(("<(", ">("), i) and not quote:
            k, depth = i + (1 if c == "`" else 2), 1
            while k < len(s) and depth:
                depth = (s[k] != "`") if c == "`" else depth + {"(": 1, ")": -1}.get(s[k], 0)
                k += 1
            body = s[i + (1 if c == "`" else 2) : k - 1]
            # an arithmetic $((…)) runs only the substitutions inside it
            arithmetic = s.startswith("$((", i) and body.endswith(")") and balanced(body[1:-1])
            inner += simple_commands(body[1:-1])[1] if arithmetic else [body]
            word, i = (word or "") + "\0", k
            continue
        elif c in "'\"" and quote in ("", c):
            quote, word = "" if quote else c, word or ""
        elif quote:
            word += c
        elif c in "&|" and s[i - 1 : i] == ">" or c == "&" and (s[i - 1 : i] == "<" or s[i + 1 : i + 2] == ">"):
            end()  # a redirect, >&2, >| f or &> f, not a command break
        elif c.isspace() or c in ";&|()<>":
            if c in "<>" and word and word.isdigit():
                word = None
            end()
            skip = skip or c in "<>"
            if c in ";&|()\n":
                cmds, words = cmds + [words], []
        else:
            word = (word or "") + c
        i += 1
    end()
    return cmds + [words], inner


def ran(command):
    """The program names a shell command runs at a command position, past the variables it sets and a prefix's options."""
    cmds, inner = simple_commands(unheredoc(command))
    out = set().union(*map(ran, inner))
    for words in cmds:
        words = [w for w in words if not re.fullmatch(r"[A-Za-z_]\w*=.*", w, re.S)]
        while words and os.path.basename(words[0]) in PREFIX:
            head = os.path.basename(words[0])
            opts = "".join(itertools.takewhile(lambda w: w.startswith("-"), words[1:]))
            if head == "command" and ("v" in opts or "V" in opts):
                words = []
                break
            takes, words = PREFIX[head], words[1:]
            while words and words[0].startswith("-"):
                w = words[0]
                # the first letter of a short flag that takes a value takes the rest, or the next word: sudo -uroot, -iu bob
                at = next((i for i, c in enumerate(w[1:], 1) if "-" + c in takes), None) if w[1:2] != "-" else None
                words = words[2:] if w in takes or at == len(w) - 1 else words[1:]
            words = words[sum(n for n in takes if isinstance(n, int)) :]
        if words and words[0] not in ("fi", "done", "esac", "}"):
            out.add(os.path.basename(words[0]))
    return out


def holders(sources, said):
    """The hooks whose source holds the words a refusal opened with."""
    for cut in (len(said), 16):
        found = {k for k in sources if k[0] == "hook" and said[:cut] in sources[k]}
        if found:
            return found
    return set()


def commits(path, days=30):
    real = os.path.realpath(path)
    r = subprocess.run(
        ["git", "-C", os.path.dirname(real), "log", f"--since={days}.days", "--oneline", "--", real],
        capture_output=True,
        text=True,
    )
    return len(r.stdout.splitlines()) if r.returncode == 0 else 0


def cmd_use(n):
    """One line per harness piece, least used first within its kind, so an audit rules on every piece it has."""
    files, parts = sessions(n), handbook_parts()
    # a part's file by its path and its real path, and a program's file too, which counts as a run of it
    paths = {os.path.abspath(path): key for _, _, path, key, _ in parts if key[0] in ("file", "run")}
    paths |= {key[1]: key for key in paths.values() if key[0] == "file"}
    paths |= {os.path.realpath(p): key for p, key in list(paths.items())}
    sources = {key: read(path) or "" for kind, _, path, key, _ in parts if kind in ("hook", "script")}
    owners, where, tools = {}, collections.defaultdict(set), set()

    def owner(name):
        """The parts a file name in a call means: the file it resolves to from here, else a part whose path ends with it."""
        p = os.path.expanduser(os.path.expandvars(PROJECT_DIR.sub(".", name)))
        real = os.path.realpath(p)
        if real in paths:
            return {paths[real]}
        tail = "/" + re.sub(r"^(?:\.{0,2}/)+", "", p)
        if os.path.exists(real) or tail.count("/") < 3:
            return set()
        return {k for link, k in paths.items() if link.endswith(tail)}

    for f in files:
        used = set()
        for transcript in [f, *glob.glob(f[:-6] + "/subagents/*.jsonl")]:
            u, loaded = session_uses(transcript)
            used |= u
            tools |= loaded
        said = [text for kind, text in used if kind == "said"]
        # a hook that refuses in JSON leaves no script name, only its words: match them to the source that holds them
        # shorter when no source holds them whole: the words stop at a value the source builds in
        keys = set().union(*(holders(sources, t) for t in said))
        for kind, name in used:
            if kind == "named":
                owners[name] = owners[name] if name in owners else owner(name)
                keys |= owners[name]
            elif kind != "said":
                keys.add((kind, name))
        for key in keys:
            where[key].add(f)
    # a module no call names is used through the script that imports or sources it
    users = {}
    for key in [k for k in sources if k[0] == "file"]:
        b = os.path.basename(key[1])
        named = re.compile(rf"\b{re.escape(b)}\b|\b(?:import|from)\s+{re.escape(b.rsplit('.', 1)[0])}\b")
        users[key] = [other for other, src in sources.items() if other != key and named.search(src)]
    grew = True
    while grew:
        grew = False
        for key, others in users.items():
            more = set().union(*(where[o] for o in others)) - where[key]
            where[key] |= more
            grew = grew or bool(more)
    rows = [
        (kind, name, len((read(path) or "").splitlines()), "lines", key, commits(path), what)
        for kind, name, path, key, what in parts
        if kind != "mcp"
    ]
    for server in sorted({mcp_server(t) for t in tools} | {x[1] for x in parts if x[0] == "mcp"}):
        size = sum(mcp_server(t) == server for t in tools)
        rows.append(("mcp", server, size, "tools", ("mcp", server), 0, ""))
    order = ["skill", "agent", "hook", "script", "doc", "mcp"]
    print(
        f"# used: of the last {len(files)} sessions and their subagents, those that loaded the skill, spawned the agent, "
        "named the script or doc in a call or loaded it as a rule, or called the MCP server; a hook counts where it refused, "
        "asked or printed, so one that only runs in silence shows no use"
    )
    for kind, name, size, unit, key, churn, what in sorted(
        rows, key=lambda r: (order.index(r[0]), len(where[r[4]]), r[1])
    ):
        seen = max((os.path.getmtime(f) for f in where[key]), default=0)
        since = f"{(time.time() - seen) / 86400:.0f}d" if seen else "never"
        print(
            f"{kind:<7}{name:<36}{size:>5} {unit:<6}used {len(where[key]):>3}/{len(files)}  last {since:<6}"
            f"{churn:>3} commits/30d  {what}".rstrip()
        )
    own, mcp = [r for r in rows if r[0] != "mcp"], [r for r in rows if r[0] == "mcp"]
    print(
        f"{len(own)} parts of our own, {sum(r[2] for r in own)} lines, {sum(r[5] for r in own)} commits in 30 days, "
        f"{sum(not where[r[4]] for r in own)} with no use in {len(files)} sessions; "
        f"{len(mcp)} MCP servers, {sum(not where[r[4]] for r in mcp)} with no call"
    )


def main(argv):
    if not argv:
        sys.exit(__doc__)
    mode, rest = argv[0], argv[1:]
    nums = [int(a) for a in rest if a.isdigit()]
    n = nums[0] if nums else 100
    if mode == "prompts":
        cmd_prompts(n)
    elif mode == "context" and rest:
        cmd_context(rest[0], n)
    elif mode == "hits":
        cmd_hits(n, dict(a.split("=", 1) for a in rest if "=" in a))
    elif mode == "setup":
        cmd_setup(n)
    elif mode == "listing":
        cmd_listing(n)
    elif mode == "triggers":
        cmd_triggers(n, dict(a.split("=", 1) for a in rest if "=" in a))
    elif mode == "gates":
        cmd_gates(n)
    elif mode == "rules":
        cmd_rules(float(rest[0]) if rest else 0.5)
    elif mode == "use":
        cmd_use(n)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
