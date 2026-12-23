#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""The ledger of a bug hunt: build the file manifest, and check that no file, entry point, lens or lead was left out."""

import csv, fnmatch, glob, os, re, subprocess, sys
from collections import Counter

LENSES = ["rule", "money", "state", "race", "error", "access", "input", "perf", "contract", "data"]
EXCLUDE = ["*.spec.*", "*.test.*", "*__tests__/*", "*__mocks__/*"]
STATUSES = {"driven", "read", "dead", "not-runnable", "gap"}
REASONS = {
    "valid": {"impact", "latent"},
    "invalid": {"false", "on-purpose", "no-reach"},
    "not-verified": {"no-rule", "out-of-reach"},
}
SEVERITIES = {"high", "med", "low"}
DATA_KINDS = {"record", "config"}
KINDS = {"route", "webhook", "consumer", "job", "command", "migration", "screen", "action"} | DATA_KINDS
USAGE = """usage: hunt_ledger.py <command> ...
  manifest <target dir> <hunt folder> [--exclude GLOB,GLOB] [--head]
        write manifest.tsv: every file tracked under the target, test files left out. The first run records HEAD;
        a later run stays on that commit and keeps the areas already set, and --head moves it to the current HEAD
  check <hunt folder> [--area A] [--lenses a,b]
        exit 1 on any gap in the ledger; an area's files sit in <hunt folder>-<area>; --area checks that area alone
the columns of every file are in the bug-hunt skill, references/records.md"""


def git(root, *args):
    r = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"git {args[0]}: {r.stderr.strip()}")
    return r.stdout


def tracked(root, target, commit, exclude):
    """Paths relative to the target, of every non-excluded file the commit tracks under it."""
    paths = git(root, "ls-tree", "-r", "-z", "--name-only", commit, "--", target).split("\0")
    rel = [os.path.relpath(p, target) for p in paths if p]
    return sorted(p for p in rel if not any(fnmatch.fnmatch(p, g) for g in exclude))


def rows(path):
    """(header fields of a leading # line, the rows as dicts); a missing file gives ({}, None)."""
    if not os.path.exists(path):
        return {}, None
    with open(path, newline="") as f:
        lines = f.read().splitlines()
    head = {}
    if lines and lines[0].startswith("#"):
        head = dict(kv.split("=", 1) for kv in lines.pop(0)[1:].split("\t"))
    data = list(csv.DictReader(lines, delimiter="\t"))
    return head, [{k: (v or "").strip() for k, v in r.items() if k} for r in data]


def manifest(target, hunt, exclude, head):
    target = os.path.realpath(target)
    root = git(target, "rev-parse", "--show-toplevel").strip()
    rel = os.path.relpath(target, root)
    out = os.path.join(hunt, "manifest.tsv")
    old, old_rows = rows(out)
    commit = old["commit"] if old and not head else git(root, "rev-parse", "HEAD").strip()
    exclude = old["exclude"].split(",") if old and not exclude else list(dict.fromkeys(EXCLUDE + (exclude or [])))
    areas = {r["path"]: r["area"] for r in old_rows or []}
    files = tracked(root, rel, commit, exclude)
    os.makedirs(hunt, exist_ok=True)
    with open(out, "w") as f:
        f.write(f"#repo={root}\ttarget={rel}\tcommit={commit}\texclude={','.join(exclude)}\n")
        f.write("area\tpath\n")
        f.writelines(f"{areas.get(p, '-')}\t{p}\n" for p in files)
    print(
        f"{out}: {len(files)} files at {commit[:10]}, {sum(1 for p in files if areas.get(p, '-') == '-')} with no area"
    )


def check_area(hunt, area, mine, paths, lenses, rules, seen_ids, classes, fails, warns):
    folder = f"{hunt}-{area}"
    if not os.path.isdir(folder):
        fails.append(f"area {area}: no folder {os.path.basename(folder)}")
    entries = rows(os.path.join(folder, "entry-points.tsv"))[1] or []
    cov = rows(os.path.join(folder, "coverage.tsv"))[1] or []
    leads = rows(os.path.join(folder, "leads.tsv"))[1] or []
    issues = rows(os.path.join(folder, "issues.tsv"))[1] or []
    callers = {c["entry"] for c in rows(os.path.join(folder, "callers.tsv"))[1] or []}
    ruled = {r["id"]: r for r in rows(os.path.join(folder, "rule-answers.tsv"))[1] or []}

    if not entries:
        fails.append(f"area with no entry point: {area}")
    for e in entries:
        if e["id"] in seen_ids:
            fails.append(f"entry point listed twice: {e['id']}")
        seen_ids.add(e["id"])
        if e["kind"] not in KINDS:
            fails.append(f"unknown kind '{e['kind']}': {e['id']}")
        if e["where"].rsplit(":", 1)[0] not in paths:
            fails.append(f"entry point outside the manifest: {e['id']} {e['where']}")
        if not e["cases"]:
            fails.append(f"entry point with no case: {e['id']}")
        if e["kind"] in DATA_KINDS and e["cases"] == "gap":
            warns.append(f"gap: no read of {e['id']}")

    covered = Counter(c["path"] for c in cov)
    fails += [f"no coverage row: {p}" for p in mine if p not in covered]
    fails += [f"coverage row listed twice: {p}" for p, n in covered.items() if n > 1]
    for c in cov:
        if c["path"] not in mine:
            fails.append(f"coverage row not in the area: {c['path']}")
        if c["status"] not in STATUSES:
            fails.append(f"unknown status '{c['status']}': {c['path']}")
        if not c["by"]:
            fails.append(f"coverage row with no case or reason: {c['path']}")
        if c["status"] == "gap":
            warns.append(f"gap: {c['path']} ({c['by']})")
        if c["status"] == "driven" and re.fullmatch(r"[\w:]+", c["by"]):
            warns.append(f"driven by one case: {c['path']} ({c['by']})")

    ids = {i["id"] for i in issues}
    for i in issues:
        classes[i["class"]] += 1
        if i["verdict"] not in REASONS:
            fails.append(f"unknown verdict '{i['verdict']}': {i['id']}")
        elif i.get("reason") not in REASONS[i["verdict"]]:
            fails.append(f"unknown reason '{i.get('reason') or ''}' for {i['verdict']}: {i['id']}")
        if i["class"] not in [*lenses, "dead", "test"]:
            fails.append(f"unknown class '{i['class']}': {i['id']}")
        if i.get("known"):  # its proof is where it is already tracked
            continue
        if i["verdict"] == "valid" or i.get("reason") == "no-rule":
            missing = [k for k in ("severity", "where", "rule", "who", "proof", "refuter", "score") if not i.get(k)]
            fails += [f"{i['id']} has no {k}" for k in missing]
            if i.get("severity") and i["severity"] not in SEVERITIES:
                fails.append(f"unknown severity '{i['severity']}': {i['id']}")
        if i.get("reason") == "no-reach":
            fails += [f"{i['id']} has no {k}" for k in ("where", "who", "proof", "refuter") if not i.get(k)]

    for r in rules:
        where = ruled.get(r["id"], {}).get("where")
        if not r.get("source"):
            fails.append(f"rule with no source: {r['id']}")
        if not where:
            fails.append(f"rule with no answer: {r['id']}")
        elif where == "no branch":
            if ruled[r["id"]].get("outcome") not in ids:
                fails.append(f"rule with no branch names no issue: {r['id']}")
        elif not re.search(r":\d", where):
            fails.append(f"rule with an unknown where '{where}': {r['id']}")

    entry_ids = {e["id"] for e in entries}
    answers = {(lead["entry"], lead["lens"]): lead["answer"] for lead in leads}
    for e in sorted(entries, key=lambda e: e["id"]):
        asked = [lens for lens in lenses if (lens == "data") == (e["kind"] in DATA_KINDS)]
        fails += [f"no answer: {e['id']} {lens}" for lens in asked if (e["id"], lens) not in answers]
        if answers.get((e["id"], "contract"), "n/a") != "n/a" and e["id"] not in callers:
            fails.append(f"no caller row: {e['id']}")
    for lead in leads:
        name = f"{lead['entry']} {lead['lens']}"
        if lead["entry"] not in entry_ids:
            fails.append(f"lead for an unknown entry point: {lead['entry']}")
        if lead["answer"] not in ("none", "n/a", "lead"):
            fails.append(f"unknown answer '{lead['answer']}': {name}")
        if lead["answer"] != "lead":
            continue
        fails += [f"lead with no {k}: {name}" for k in ("where", "claim", "case", "outcome") if not lead.get(k)]
        if lead.get("outcome") == "spec-question":
            fails.append(f"spec-question is no outcome: {name} takes a no-rule issue row")
        elif lead.get("outcome") and lead["outcome"] != "no-bug" and lead["outcome"] not in ids:
            fails.append(f"lead names a missing issue: {lead['outcome']}")

    status = ", ".join(f"{k} {n}" for k, n in sorted(Counter(c["status"] for c in cov).items()))
    verdicts = ", ".join(f"{k} {n}" for k, n in sorted(Counter(i["verdict"] for i in issues).items()))
    n_leads = sum(1 for lead in leads if lead["answer"] == "lead")
    print(
        f"{area}: {len(mine)} files ({status}), {len(entries)} entry points, {n_leads} leads, issues: {verdicts or 'none'}"
    )


def check(hunt, lenses, only):
    fails, warns = [], []
    hunt = hunt.rstrip("/")
    head, man = rows(os.path.join(hunt, "manifest.tsv"))
    if man is None:
        sys.exit(f"no manifest.tsv in {hunt}: run manifest first")
    paths = [r["path"] for r in man]
    fails += [f"listed twice: {p}" for p, n in Counter(paths).items() if n > 1]
    fails += [f"no area: {r['path']}" for r in man if r["area"] in ("", "-")]
    at_commit = set(tracked(head["repo"], head["target"], head["commit"], head["exclude"].split(",")))
    fails += [f"tracked at the commit, not in the manifest: {p}" for p in sorted(at_commit - set(paths))]
    fails += [f"in the manifest, not tracked at the commit: {p}" for p in sorted(set(paths) - at_commit)]

    areas = sorted({r["area"] for r in man} - {"", "-"})
    for folder in sorted(glob.glob(glob.escape(hunt) + "-*/")):
        name = os.path.basename(folder.rstrip("/"))
        if name[len(os.path.basename(hunt)) + 1 :] not in areas:
            fails.append(f"folder of no area: {name}")
    if only and only not in areas:
        sys.exit(f"no area {only} in the manifest")

    rules = rows(os.path.join(hunt, "rules.tsv"))[1]
    if rules is None:
        fails.append("no rules.tsv: write the outside rules, or the header alone with the reason in scope.md")
    fails += [f"rule with no area: {r['id']}" for r in rules or [] if r["area"] not in areas]

    seen_ids, classes = set(), Counter()
    for area in [only] if only else areas:
        mine = [r["path"] for r in man if r["area"] == area]
        mine_rules = [r for r in rules or [] if r["area"] == area]
        check_area(hunt, area, mine, paths, lenses, mine_rules, seen_ids, classes, fails, warns)

    warns += [f"no issue under lens: {lens}" for lens in lenses if not classes[lens]]
    for w in warns:
        print(f"WARN {w}")
    for f in fails:
        print(f"FAIL {f}")
    print("ok" if not fails else f"{len(fails)} to close")
    sys.exit(1 if fails else 0)


def option(args, name, default):
    if name not in args:
        return default
    i = args.index(name)
    if i + 1 >= len(args):
        sys.exit(USAGE)
    value = args[i + 1].split(",")
    del args[i : i + 2]
    return value


def main():
    args = sys.argv[1:]
    if args and args[0] in ("-h", "--help"):
        return print(USAGE)
    exclude = option(args, "--exclude", None)
    lenses = option(args, "--lenses", LENSES)
    only = option(args, "--area", [None])[0]
    head = "--head" in args
    args = [a for a in args if a != "--head"]
    if len(args) == 3 and args[0] == "manifest":
        manifest(args[1], args[2], exclude, head)
    elif len(args) == 2 and args[0] == "check":
        check(args[1], lenses, only)
    else:
        sys.exit(USAGE)


if __name__ == "__main__":
    main()
