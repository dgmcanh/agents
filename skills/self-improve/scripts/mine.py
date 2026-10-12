#!/usr/bin/env python3
"""Mine this workspace's Claude Code transcripts for what the user keeps asking, correcting and hitting.

  mine.py prompts [N]            every real user prompt of the last N sessions (default 100), one line each
  mine.py context <regex> [N]    each prompt matching regex, the commands that followed, and the final reply
  mine.py hits [N] [name=regex]  tool results that tripped a hook, a commit check or a permission gate
  mine.py lint <dir>             check the frontmatter of every SKILL.md under dir; exit 1 on any failure
"""
import collections, json, os, re, sys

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
NOISE = re.compile(r"^\s*<(task-notification|bash-|local-command|command-|system-reminder)|^\s*(Base directory for this skill|This session is being continued|\[Request interrupted|Caveat:)")


def sessions(n):
    d = os.path.expanduser("~/.claude/projects/" + re.sub(r"[/.]", "-", os.getcwd()))
    files = sorted((os.path.join(d, f) for f in os.listdir(d) if f.endswith(".jsonl")), key=os.path.getmtime, reverse=True)
    return files[1 : n + 1]  # the newest is this session


def rows(path):
    for line in open(path, encoding="utf-8", errors="replace"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") in ("user", "assistant") and isinstance(d.get("message"), dict):
            yield d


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
                    tools += [str((x.get("input") or {}).get("command") or (x.get("input") or {}).get("skill") or x.get("name"))[:140] for x in c if x.get("type") == "tool_use"]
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
            t = text(d["message"]["content"], "tool_result")
            for k, p in pats.items():
                m = re.search(p, t)
                if m:
                    count[k] += 1
                    where[k].add(os.path.basename(f)[:8])
                    sample.setdefault(k, t[max(0, m.start() - 160) : m.end() + 160])
    for k, v in count.most_common():
        print(f"{k}: {v} hits in {len(where[k])} sessions")
        print("   e.g.", " ".join(sample[k].split())[:300])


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
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
