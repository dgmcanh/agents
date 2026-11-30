"""The git checks repos-sync and pr-land's clean-merged share: each moves a ref, pushes or decides whether a branch landed."""

import os
import pathlib
import subprocess
import sys


def git(repo, *args, env=None):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=env)


def out(repo, *args):
    r = git(repo, *args)
    return r.stdout.strip() if r.returncode == 0 else None


def ok(repo, *args):
    return git(repo, *args).returncode == 0


def worktrees(repo):
    """Every worktree as {path, branch or None, detached}, from `git worktree list --porcelain`."""
    trees, cur = [], None
    for line in (out(repo, "worktree", "list", "--porcelain") or "").splitlines():
        if line.startswith("worktree "):
            cur = {"path": line[9:], "branch": None, "detached": False}
            trees.append(cur)
        elif line.startswith("branch refs/heads/") and cur:
            cur["branch"] = line[18:]
        elif line == "detached" and cur:
            cur["detached"] = True
    return trees


def worktree_of(repo, branch):
    return next((t["path"] for t in worktrees(repo) if t["branch"] == branch), None)


def dirty(path):
    return bool(out(path, "status", "--porcelain"))


def ff_branch(repo, branch, target):
    """Move a branch to target, fast-forward only. One word: ok, ok-worktree, uptodate, ahead, dirty, diverged, fail."""
    cur = out(repo, "rev-parse", "-q", "--verify", f"refs/heads/{branch}")
    if cur is None:
        return "fail"
    if cur == target:
        return "uptodate"
    if ok(repo, "merge-base", "--is-ancestor", target, cur):
        return "ahead"
    if not ok(repo, "merge-base", "--is-ancestor", cur, target):
        return "diverged"
    wt = worktree_of(repo, branch)
    if wt is None:
        return "ok" if ok(repo, "update-ref", f"refs/heads/{branch}", target, cur) else "fail"
    if dirty(wt):
        return "dirty"
    return "ok-worktree" if ok(wt, "merge", "--ff-only", "-q", target) else "fail"


def owner_env(owner):
    """The env that runs gh, and git through gh's credential helper, as the logged-in gh account named owner, else as is."""
    r = subprocess.run(["gh", "auth", "token", "-h", "github.com", "--user", owner], capture_output=True, text=True)
    return {**os.environ, "GH_TOKEN": r.stdout.strip()} if r.returncode == 0 else None


def push_local(repo, branch, url, remote, env=None):
    """Push a local branch ahead of what the remote holds; never a force. One word: pushed, uptodate, diverged, fail."""
    cur = out(repo, "rev-parse", "-q", "--verify", f"refs/heads/{branch}")
    if cur is None:
        return "fail"
    if cur == remote:
        return "uptodate"
    if not ok(repo, "merge-base", "--is-ancestor", remote, cur):
        return "diverged"
    return "pushed" if git(repo, "push", "-q", url, f"{cur}:refs/heads/{branch}", env=env).returncode == 0 else "fail"


def resolved_wt(wt, remote):
    """A conflict worktree whose merge is committed, clean and pushed is done: resolved, else pending."""
    if ok(wt, "rev-parse", "-q", "--verify", "MERGE_HEAD") or dirty(wt):
        return "pending"
    return "resolved" if out(wt, "rev-parse", "HEAD") == remote else "pending"


def closed_pr(repo, branch, closed):
    """closed: (headRefName, headRefOid, number) rows. The closed-unmerged PR holding the tip, or one that misses it."""
    tip = out(repo, "rev-parse", "-q", "--verify", f"refs/heads/{branch}")
    if tip is None:
        return ""
    last = None
    for name, oid, n in closed:
        if name != branch:
            continue
        last = n
        if tip == oid or (
            ok(repo, "cat-file", "-e", f"{oid}^{{commit}}") and ok(repo, "merge-base", "--is-ancestor", tip, oid)
        ):
            return f"closed-unmerged #{n}"
    return f"closed-unmerged #{last}, local commits after it" if last else ""


def contained(repo, tip, merge):
    """True when merging tip into the merge commit changes nothing, so every change on tip is in it."""
    common = out(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
    attrs = pathlib.Path(common or "", "info", "attributes")
    # a merge driver there can drop the tip's side and still merge clean
    if attrs.is_file() and "merge" in attrs.read_text(errors="replace"):
        return False
    empty = out(repo, "hash-object", "-t", "tree", "/dev/null")
    env = {**os.environ, "GIT_ATTR_NOSYSTEM": "1"}
    args = [f"--attr-source={empty}", "-c", "core.attributesFile=/dev/null", "merge-tree", "--write-tree", merge, tip]
    r = git(repo, *args, env=env)
    return r.returncode == 0 and r.stdout.strip() == out(repo, "rev-parse", "-q", "--verify", f"{merge}^{{tree}}")


def ignore_noise(repo):
    """Exclude nested worktree folders and node_modules symlinks, which make the checkout read dirty and skip every branch."""
    main = pathlib.Path(repo).resolve()
    exclude = pathlib.Path(out(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"), "info", "exclude")
    exclude.parent.mkdir(parents=True, exist_ok=True)
    lines = exclude.read_text().splitlines() if exclude.exists() else []
    add = [] if "node_modules" in lines else ["node_modules"]
    for t in worktrees(repo):
        p = pathlib.Path(t["path"])
        if main in p.parents:
            top = p.relative_to(main).parts[0]
            if not ok(repo, "check-ignore", "-q", f"{top}/") and f"/{top}/" not in lines + add:
                add.append(f"/{top}/")
    if add:
        with exclude.open("a") as f:
            f.write("".join(f"{x}\n" for x in add))


if __name__ == "__main__":
    print(__doc__, file=sys.stderr)
    sys.exit(2)
