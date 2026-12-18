#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Sync every source/ checkout, update the open pull requests, remove what merged PRs left behind. Run from the workspace root.

usage: repos_sync.py [run] [<pr-url>...]          sync, update every open PR you opened (or those given), prune --yes, land board items
       repos_sync.py sync                         phase 1: fetch every source/ repo and fast-forward its local branches
       repos_sync.py update [<pr-url>...]         phase 2: merge each open PR's own base into its head and push it back
       repos_sync.py prune [--branches | --yes]   phase 3: no flag only reports; --branches deletes branches; --yes both
"""

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from gitops import (  # noqa: E402
    closed_pr,
    contained,
    dirty,
    ff_branch,
    git,
    ignore_noise,
    ignored_work,
    ok,
    out,
    owner_env,
    push_local,
    resolved_wt,
    worktrees,
)

WORKSPACES = pathlib.Path.home() / "workspace"


def slug_of(repo):
    url = out(repo, "remote", "get-url", "origin") or ""
    return re.sub(r"\.git$", "", re.sub(r".*github\.com[:/]", "", url)) if "github.com" in url else ""


def gh(*args, owner=None):
    env = owner_env(owner) if owner else None
    return subprocess.run(["gh", *args], capture_output=True, text=True, env=env)


def in_parallel(fn, repos):
    with ThreadPoolExecutor() as pool:
        for text in pool.map(fn, repos):
            if text:
                print(text, flush=True)


def git_repos(*folders):
    return [str(p) for f in folders for p in sorted(pathlib.Path(f).glob("*/")) if (p / ".git").exists()]


def sync_repo(repo):
    owner = slug_of(repo).split("/")[0] or None
    r = git(repo, "fetch", "--all", "--prune", "--tags", env=owner_env(owner) if owner else None)
    if r.returncode:
        return f"{repo}: FETCH FAILED: {(r.stdout + r.stderr).strip()}"
    ignore_noise(repo)
    cur = out(repo, "branch", "--show-current")
    is_dirty = " dirty" if dirty(repo) else ""
    ff, skip = [], []
    for br in (out(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads/") or "").split():
        up = out(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", f"{br}@{{u}}")
        target = up and out(repo, "rev-parse", "-q", "--verify", up)
        if not target:
            continue
        res = ff_branch(repo, br, target)
        if res in ("ok", "ok-worktree"):
            ff.append(br)
        elif res in ("dirty", "diverged"):
            skip.append(f"{br}({res})")
        elif res != "uptodate" and res != "ahead":
            skip.append(f"{br}(failed)")
    return f"{repo} [{cur or 'detached'}]{is_dirty} ff: {' '.join(ff) or 'none'} skipped: {' '.join(skip) or 'none'}"


def sync():
    repos = git_repos("source")
    if not list(pathlib.Path("source").glob("*/")):
        print("no source/ folder here — run this from the workspace root")
        return 1
    in_parallel(sync_repo, repos)
    return 0


def ff_note(repo, branch, target):
    return {
        "ok": f" + local {branch}",
        "ok-worktree": f" + local {branch} (in its worktree)",
        "dirty": f" (local {branch} dirty in its worktree, left alone)",
        "diverged": f" (local {branch} diverged, left alone)",
    }.get(ff_branch(repo, branch, target), "")


def checkouts():
    """owner/repo -> local checkout, from the remotes of every repo under a bench/ or source/ folder."""
    found = {}
    for gitdir in sorted(WORKSPACES.glob("*/bench/*/.git")) + sorted(WORKSPACES.glob("*/source/*/.git")):
        slug = slug_of(gitdir.parent)
        if slug:
            found.setdefault(slug, str(gitdir.parent))
    return found


def open_prs(urls):
    if urls:
        return [(u, re.sub(r".*github\.com/([^/]+)/.*", r"\1", u)) for u in urls]
    status = gh("auth", "status", "-h", "github.com", "--json", "hosts", "--jq", '.hosts["github.com"][].login')
    logins = status.stdout.split() or [None]
    prs = []
    for login in logins:
        r = gh(
            "search",
            "prs",
            "--author=@me",
            "--state=open",
            "--limit",
            "50",
            "--json",
            "url",
            "--jq",
            ".[].url",
            owner=login,
        )
        prs += [(u, login) for u in r.stdout.split()]
    return prs


def bottom_up(queue):
    """A PR waits for the PR its base branch belongs to; a cycle keeps the given order."""
    order, queue = [], list(queue)
    while queue:
        heads = {(q["slug"], q["head"]) for q in queue}
        pick = next((q for q in queue if (q["slug"], q["base"]) not in heads), None)
        if pick is None:
            return order + queue
        order.append(pick)
        queue.remove(pick)
    return order


def update(urls):
    work = pathlib.Path(os.environ.get("TMPDIR", tempfile.gettempdir()), "pr-update")
    work.mkdir(parents=True, exist_ok=True)
    local = checkouts()
    prs = open_prs(urls)
    if not prs:
        print("no open PRs")
        return 0
    fields = "number,state,headRefName,baseRefName,headRepositoryOwner,headRepository,isCrossRepository"
    queue = []
    for url, acct in prs:
        slug = re.sub(r".*github\.com/([^/]+/[^/]+)/pull/.*", r"\1", url)
        repo = local.get(slug)
        if not repo:
            # a searched PR outside this workspace is passed over silently
            if urls:
                print(f"SKIP {url}: no local checkout under bench/ or source/")
            continue
        r = gh("pr", "view", url, "--json", fields, owner=acct)
        if r.returncode:
            print(f"SKIP {url}: cannot read PR")
            continue
        meta = json.loads(r.stdout)
        if meta["state"] != "OPEN":
            print(f"SKIP {url}: state {meta['state']}")
            continue
        head = meta["headRefName"]
        # a PR only counts when its feature branch exists locally
        if not ok(repo, "show-ref", "-q", "--verify", f"refs/heads/{head}"):
            print(f"SKIP {url}: no local branch {head}")
            continue
        head_url = f"https://github.com/{slug}.git"
        if meta["isCrossRepository"]:
            head_url = f"https://github.com/{meta['headRepositoryOwner']['login']}/{meta['headRepository']['name']}.git"
        queue.append(
            {
                "url": url,
                "num": meta["number"],
                "head": head,
                "base": meta["baseRefName"],
                "slug": slug,
                "head_url": head_url,
                "repo": repo,
                "acct": acct,
            }
        )
    if not queue:
        print("nothing to update")
        return 0
    for q in bottom_up(queue):
        update_pr(q, work)
    return 0


def update_pr(q, work):
    url, head, base, repo, head_url = q["url"], q["head"], q["base"], q["repo"], q["head_url"]
    env = owner_env(q["acct"]) if q["acct"] else None
    wt = work / f"{q['slug'].replace('/', '-')}-{q['num']}"
    if git(repo, "fetch", "-q", head_url, head, env=env).returncode:
        print(f"FAIL {url}: fetch head")
        return
    head_sha = out(repo, "rev-parse", "FETCH_HEAD")
    if wt.is_dir():
        if resolved_wt(str(wt), head_sha) != "resolved":
            print(f"SKIP {url}: worktree {wt} still there (unresolved conflict?)")
            return
        print(f"OK   {url}: conflict resolved and pushed{ff_note(repo, head, head_sha)}")
        if hidden := ignored_work(str(wt)):
            print(f"SKIP {url}: worktree {wt} kept, ignored files {', '.join(hidden[:3])}")
        else:
            git(repo, "worktree", "remove", str(wt))
        return
    # push local commits the remote head lacks first, fast-forward only, so the PR carries them before the merge
    push_note, pushed = "", push_local(repo, head, head_url, head_sha, env=env)
    if pushed == "pushed":
        head_sha, push_note = out(repo, "rev-parse", f"refs/heads/{head}"), f" + pushed local {head}"
    elif pushed == "diverged":
        push_note = f" (local {head} diverged, not pushed)"
    elif pushed == "fail":
        print(f"FAIL {url}: pushing local {head} rejected (remote moved?)")
        return
    if git(repo, "fetch", "-q", "origin", base, env=env).returncode:
        print(f"FAIL {url}: fetch base")
        return
    base_sha = out(repo, "rev-parse", "FETCH_HEAD")
    base_note = ff_note(repo, base, base_sha)
    if ok(repo, "merge-base", "--is-ancestor", base_sha, head_sha):
        print(f"OK   {url}: already has {base}{push_note}{ff_note(repo, head, head_sha)}{base_note}")
        return
    # detached worktree: the shared checkout's branches are never touched
    if git(repo, "worktree", "add", "-q", "--detach", str(wt), head_sha).returncode:
        print(f"FAIL {url}: worktree")
        return
    if git(wt, "merge", "--no-edit", base_sha).returncode == 0:
        if git(wt, "push", "-q", head_url, f"HEAD:refs/heads/{head}", env=env).returncode == 0:
            merged = out(wt, "rev-parse", "HEAD")
            print(f"OK   {url}: merged {base} into {head}, pushed{push_note}{ff_note(repo, head, merged)}{base_note}")
            git(repo, "worktree", "remove", "--force", str(wt))
        else:
            print(f"FAIL {url}: push rejected (head moved?) — worktree {wt}")
    else:
        print(
            f"CONFLICT {url}:{push_note} merging {base} into {head} — resolve in {wt}, then: "
            f"git -C {wt} commit --no-edit && git -C {wt} push {head_url} HEAD:refs/heads/{head}"
        )
        for f in (out(wt, "diff", "--name-only", "--diff-filter=U") or "").splitlines():
            print(f"    {f}")


class Prune:
    def __init__(self, repo, remove_worktrees, remove_branches):
        self.repo, self.wt_yes, self.br_yes = repo, remove_worktrees, remove_branches
        self.lines, self.asked = [], {}

    def say(self, line):
        self.lines.append(line)

    def merged_head(self, commit):
        return any(oid == commit for _, oid, _ in self.merged)

    def own_merged(self, branch):
        """(head, merge commit) of the branch's merged PRs; one gh call when the bulk list misses it."""
        own = [(oid, mc) for name, oid, mc in self.merged if name == branch]
        if own:
            return own
        if branch not in self.asked:
            # the bulk list stops at 1000 closed PRs, and a pr-<n> review branch carries no head name
            n = re.match(r"pr-(\d+)", branch)
            args = ("pr", "view", n[1]) if n else ("pr", "list", "--head", branch, "--state", "merged")
            r = gh(*args, "--repo", self.slug, "--json", "headRefOid,mergeCommit,mergedAt", owner=self.owner)
            prs = json.loads(r.stdout or "null") if r.returncode == 0 else []
            prs = prs if isinstance(prs, list) else [prs]
            self.asked[branch] = [
                (p["headRefOid"], (p["mergeCommit"] or {}).get("oid", "-")) for p in prs if p and p.get("mergedAt")
            ]
        return self.asked[branch]

    def landed(self, branch):
        """The tip is a merged PR's head, or for one of its own merged PRs an ancestor of the head or held whole by the merge commit."""
        tip = out(self.repo, "rev-parse", "-q", "--verify", f"refs/heads/{branch}")
        if tip is None:
            return False
        if self.merged_head(tip):
            return True
        for oid, mc in self.own_merged(branch):
            if tip == oid:
                return True
            if ok(self.repo, "cat-file", "-e", f"{oid}^{{commit}}") and ok(
                self.repo, "merge-base", "--is-ancestor", tip, oid
            ):
                return True
            if contained(self.repo, tip, mc):
                return True
        return False

    def run(self):
        repo = self.repo
        git(repo, "worktree", "prune")
        ignore_noise(repo)
        slug = slug_of(repo)
        if not slug:
            return ""
        self.slug, self.owner = slug, slug.split("/")[0]
        owner = self.owner
        fields = "headRefName,headRefOid,number,mergedAt,mergeCommit"
        r = gh("pr", "list", "--repo", slug, "--state", "closed", "--limit", "1000", "--json", fields, owner=owner)
        if r.returncode:
            return f"{repo}: gh pr list failed, skipped"
        prs = json.loads(r.stdout)
        self.merged = [
            (p["headRefName"], p["headRefOid"], (p["mergeCommit"] or {}).get("oid", "-")) for p in prs if p["mergedAt"]
        ]
        self.closed = [(p["headRefName"], p["headRefOid"], str(p["number"])) for p in prs if not p["mergedAt"]]
        r = gh("pr", "list", "--repo", slug, "--state", "open", "--limit", "1000", "--json", "headRefName", owner=owner)
        if r.returncode:
            return f"{repo}: gh pr list failed, skipped"
        self.open = {p["headRefName"] for p in json.loads(r.stdout)}
        main = os.path.abspath(repo)
        trees = [t for t in worktrees(repo) if t["path"] != main]
        for t in (t for t in trees if t["branch"]):
            self.branch_worktree(t["path"], t["branch"])
        for t in (t for t in trees if t["detached"]):
            self.detached_worktree(t["path"])
        self.branches({t["branch"] for t in worktrees(repo) if t["branch"]})
        return "\n".join(self.lines)

    def branch_worktree(self, path, branch):
        if branch in self.open:
            return self.say(f"keep   {path} ({branch}: open PR)")
        if not self.landed(branch):
            c = closed_pr(self.repo, branch, self.closed)
            return self.say(f"keep   {path} ({branch}: {c or 'no merged PR holding its tip'})")
        if dirty(path):
            return self.say(f"keep   {path} ({branch}: dirty)")
        if hidden := ignored_work(path):
            return self.say(f"keep   {path} ({branch}: ignored files {', '.join(hidden[:3])})")
        if not self.wt_yes:
            return self.say(f"would remove {path} ({branch}: PR merged, clean)")
        if not ok(self.repo, "worktree", "remove", path):
            return self.say(f"FAIL   {path} ({branch}): worktree remove")
        # -D, because landed() already proved every commit is in a merged PR
        note = " + branch" if ok(self.repo, "branch", "-D", branch) else " (branch kept)"
        self.say(f"removed {path} ({branch}){note}")

    def detached_worktree(self, path):
        """Nothing is lost when it is clean and HEAD is on a remote branch or a merged PR's head."""
        head = out(path, "rev-parse", "HEAD")
        if head is None:
            return self.say(f"keep   {path} (detached: unreadable)")
        if not out(
            self.repo, "for-each-ref", "--contains", head, "--count", "1", "refs/remotes"
        ) and not self.merged_head(head):
            return self.say(f"keep   {path} (detached: HEAD on no remote branch)")
        if dirty(path):
            return self.say(f"keep   {path} (detached: dirty)")
        if hidden := ignored_work(path):
            return self.say(f"keep   {path} (detached: ignored files {', '.join(hidden[:3])})")
        if not self.wt_yes:
            return self.say(f"would remove {path} (detached, clean, HEAD on remote)")
        removed = ok(self.repo, "worktree", "remove", path)
        self.say(f"removed {path} (detached)" if removed else f"FAIL   {path} (detached): worktree remove")

    def branches(self, busy):
        """Branches no worktree has checked out, the main checkout included."""
        gone, kept = [], []
        for br in (out(self.repo, "for-each-ref", "--format=%(refname:short)", "refs/heads/") or "").split():
            if br in busy or br in self.open:
                continue
            if self.landed(br):
                if not self.br_yes or ok(self.repo, "branch", "-D", "-q", br):
                    gone.append(br)
                else:
                    kept.append(f"{br}(failed)")
            elif self.own_merged(br):
                kept.append(f"{br}(commits-after-merge)")
            elif c := closed_pr(self.repo, br, self.closed):
                kept.append(f"{br}({c})")
            elif not out(self.repo, "for-each-ref", "--contains", br, "--count", "1", "refs/remotes"):
                kept.append(f"{br}(unpushed, no merged PR)")
        if gone or kept:
            verb = "deleted" if self.br_yes else "would-delete"
            self.say(
                f"{self.repo} branches {verb}: {' '.join(gone) or 'none'}"
                + (f" kept: {' '.join(kept)}" if kept else "")
            )


def prune(flag):
    wt_yes, br_yes = flag == "--yes", flag in ("--yes", "--branches")
    in_parallel(lambda r: Prune(r, wt_yes, br_yes).run(), git_repos("source", "bench"))
    return 0


def main(argv):
    cmd = argv[0] if argv and argv[0] in ("run", "sync", "update", "prune") else "run"
    args = argv[1:] if argv and argv[0] == cmd else argv
    if args and args[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if cmd == "sync":
        return sync()
    if cmd == "update":
        return update(args)
    if cmd == "prune":
        return prune(args[0] if args else "")
    print("== sync ==", flush=True)
    sync()
    print("== pull requests ==", flush=True)
    update(args)
    print("== cleanup ==", flush=True)
    prune("--yes")
    return board()


def board():
    if not pathlib.Path(".workspace/board").is_dir():
        return 0
    print("== board ==", flush=True)
    if not shutil.which("qboard"):
        print("qboard is not on the PATH, so no board item was landed or compacted", flush=True)
        return 1
    subprocess.run(["qboard", "prs"])
    subprocess.run(["qboard", "compact"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
