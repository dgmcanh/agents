#!/usr/bin/env -S uv run --script
"""Mine this workspace's Claude Code transcripts for what the user keeps asking, correcting and hitting.

mine.py prompts [N]            every real user prompt of the last N sessions (default 100), one line each
mine.py context <regex> [N]    each prompt matching regex, the commands that followed, and the final reply
mine.py hits [N] [name=regex]  tool results that tripped a hook, a commit check or a permission gate
mine.py lint <dir>             check the frontmatter of every SKILL.md under dir; exit 1 on any failure
mine.py setup [N]              what the setup costs: first-request and peak context, effort and model share, per-turn hook text
mine.py listing [N]            the newest session's skill listing (names that lost their description) and instruction files
mine.py triggers [N] skill=re  per skill, the sessions where it loaded before the first tool call matching re
mine.py gates [N]              hook refusals per hook, per 100 requests by context, and how often the refused call came back unchanged
mine.py rules [floor]          pairs of rule lines across CLAUDE.md, its imports, .claude docs, skills, agents and memory that share most wording (floor 0.5)
"""

import collections, glob, json, os, re, sys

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
PRICE = {"opus": 5, "sonnet": 3, "haiku": 1}  # relative input price per model family, for a cost index
COMMAND = re.compile(r"<command-name>/?([\w:-]+)</command-name>")
TOOL_HOOK = re.compile(r"(PreToolUse|PostToolUse):\w+ hook error: \[[^\]]*?([\w-]+\.(?:py|sh|js))")
HOOK_FILE = re.compile(r"([\w-]+\.(?:py|sh|js))")
LISTED = re.compile(r"^- ((?:[\w./-]+:)?[\w./-]+)(:?)", re.M)


def project_dirs():
    """This workspace's project folder in every Claude account (~/.claude, ~/.claude-<account>)."""
    slug = re.sub(r"[/.]", "-", os.getcwd())
    homes = [
        os.path.expanduser("~/.claude"),
        *glob.glob(os.path.expanduser("~/.claude-*")),
        os.environ.get("CLAUDE_CONFIG_DIR", ""),
    ]
    return [os.path.join(h, "projects", slug) for h in homes if h]


def sessions(n):
    """The workspace's transcripts from every Claude account, newest first."""
    found = {os.path.realpath(p) for d in project_dirs() for p in glob.glob(os.path.join(d, "*.jsonl"))}
    files = sorted(found, key=os.path.getmtime, reverse=True)
    me = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if me:
        return [f for f in files if os.path.basename(f) != me + ".jsonl"][:n]
    return files[1 : n + 1]  # the newest is this session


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
            c = next((v for k, v in PRICE.items() if k in model), 5) * (
                u.get("input_tokens", 0)
                + 1.25 * u.get("cache_creation_input_tokens", 0)
                + 0.1 * u.get("cache_read_input_tokens", 0)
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
    for f in sessions(n):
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


def cmd_gates(n):
    buckets = (100_000, 200_000, 400_000, 10**9)
    reqs, refused, repeated = collections.Counter(), collections.Counter(), collections.Counter()
    by_ctx = collections.Counter()
    for f in sessions(n):
        seen, inputs, pending, last = set(), {}, None, 0
        for d in records(f):
            a, m = d.get("attachment") or {}, d.get("message")
            if a.get("type") == "hook_blocking_error":
                hook = HOOK_FILE.search(json.dumps(a.get("blockingError")))
                refused[f"{a.get('hookEvent')}:{hook.group(1) if hook else '?'}"] += 1
                by_ctx[next(b for b in buckets if last <= b)] += 1
            if not isinstance(m, dict):
                continue
            if d.get("type") == "user" and isinstance(m.get("content"), list):
                for x in m["content"]:
                    hit = TOOL_HOOK.search(text([x], "tool_result")) if x.get("type") == "tool_result" else None
                    if hit:
                        key = f"{hit.group(1)}:{hit.group(2)}"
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
    """Every file an agent reads rules from here: CLAUDE.md and its imports, .claude docs, skills and agents, memory."""
    paths = [p for p in ("CLAUDE.md", "AGENTS.md") if os.path.exists(p)]
    paths += [i for p in list(paths) for i in imports(p)]
    for pat in (
        ".claude/docs/**/*.md",
        ".claude/skills/*/SKILL.md",
        ".claude/skills/*/references/*.md",
        ".claude/agents/*.md",
    ):
        paths += sorted(glob.glob(pat, recursive=True))
    # a docs subfolder with its own README is a topic's product docs, not rules
    topics = tuple(os.path.dirname(r) + "/" for r in glob.glob(".claude/docs/*/README.md"))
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


def cmd_lint(root):
    bad = 0
    for d, dirs, files in os.walk(root, followlinks=True):
        dirs[:] = [x for x in dirs if not (x == "draft" or x.startswith("draft-"))]
        if "SKILL.md" not in files:
            continue
        path = os.path.join(d, "SKILL.md")
        meta = frontmatter(path)
        problems = ["no frontmatter"] if meta is None else []
        for k in ("name", "description"):
            if meta is not None and not meta.get(k):
                problems.append(f"no {k}")
        desc = (meta or {}).get("description", "")
        if "<" in desc or ">" in desc:
            problems.append("angle bracket in description")
        if len(desc) > 1024:
            problems.append(f"description is {len(desc)} chars, over 1024")
        for p in problems:
            print(f"{path}: {p}")
        bad += bool(problems)
    sys.exit(1 if bad else 0)


def main(argv):
    if not argv:
        sys.exit(__doc__)
    mode, rest = argv[0], argv[1:]
    if mode == "lint" and rest:
        return cmd_lint(rest[0])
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
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
