#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""A review bot's threads on your own pull requests, per 1000 added lines, by month and by ISO week.

usage: review-threads.py OWNER [--bot LOGIN] [--since YYYY-MM-DD]

Reads GitHub through `gh` and writes nothing. A thread counts whether or not its claim was valid and added lines
include generated files, so read the trend over months, never one week.
"""

import argparse, collections, datetime, json, subprocess, sys

QUERY = """query($q:String!,$c:String){search(query:$q,type:ISSUE,first:40,after:$c){issueCount
 pageInfo{hasNextPage endCursor} nodes{... on PullRequest{additions createdAt
 reviewThreads(first:100){nodes{comments(first:1){nodes{author{login}}}}}}}}}"""
SEARCH_CAP = 1000


def fetch(owner, bot, since):
    rows, cursor = [], None
    search = f"q=author:@me org:{owner} is:pr created:>={since}"
    while True:
        args = ["gh", "api", "graphql", "-f", f"query={QUERY}", "-f", search]
        p = subprocess.run(args + (["-f", f"c={cursor}"] if cursor else []), capture_output=True, text=True)
        if p.returncode:
            sys.exit(p.stderr.strip()[:500])
        found = json.loads(p.stdout)["data"]["search"]
        if found["issueCount"] > SEARCH_CAP:
            sys.exit(
                f"{found['issueCount']} pull requests since {since}; GitHub lists {SEARCH_CAP}. Pass a later --since."
            )
        for pr in found["nodes"]:
            # shortcut: reads a pull request's first 100 threads, page them once one passes that
            firsts = [(t["comments"]["nodes"] or [{}])[0].get("author") or {} for t in pr["reviewThreads"]["nodes"]]
            bots = sum(1 for a in firsts if a.get("login") == bot)
            rows.append({"created": pr["createdAt"][:10], "add": pr["additions"], "bot": bots})
        if not found["pageInfo"]["hasNextPage"]:
            return rows
        cursor = found["pageInfo"]["endCursor"]


def summary(rows):
    """{period: (pull requests, added lines, bot threads, threads per 1000 added lines)}, months then ISO weeks."""
    out = {}
    for fmt in ("%Y-%m", "%G-W%V"):
        groups = collections.defaultdict(list)
        for r in rows:
            groups[datetime.date.fromisoformat(r["created"]).strftime(fmt)].append(r)
        for period in sorted(groups):
            add, bot = sum(r["add"] for r in groups[period]), sum(r["bot"] for r in groups[period])
            out[period] = (len(groups[period]), add, bot, round(1000 * bot / add, 2) if add else 0.0)
    return out


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument("owner")
    p.add_argument("--bot", default="coderabbitai")
    p.add_argument("--since", default=(datetime.date.today() - datetime.timedelta(days=120)).isoformat())
    a = p.parse_args(argv)
    periods = summary(fetch(a.owner, a.bot, a.since))
    print("period | pull requests | added lines | bot threads | per 1000 added lines")
    for period, cells in periods.items():
        print(" | ".join([period, *map(str, cells)]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
