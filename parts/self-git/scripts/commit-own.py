# /// script
# requires-python = ">=3.14"
# ///
"""Commit only your own hunks of files another session also edits: uv run commit-own.py <repo> <patch> -m <message>.

The patch is `git diff HEAD -U0 -- <files>` with the other session's hunks deleted.
"""

import argparse
import difflib
import importlib.util
import os
import pathlib
import re
import subprocess
import sys
import tempfile

# the message check is git-guard's, which self-git does not wire as a hook
GUARD = pathlib.Path(__file__).resolve().parents[2] / "alteos-git" / "hooks" / "git-guard.py"
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@(.*)$")


def git(repo, *args, env=None, data=None):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, env=env, input=data)
    if r.returncode:
        raise SystemExit(f"git {' '.join(args)}: {(r.stderr or r.stdout).strip()}")
    return r.stdout.strip()


def problems(message):
    spec = importlib.util.spec_from_file_location("git_guard", GUARD)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    return guard.problems(message)


def renumber(patch):
    """Each hunk's new-side start from its old side, since the deleted hunks of others shifted the numbers git diff wrote."""
    out, delta, lines, i = [], 0, patch.splitlines(keepends=True), 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("diff --git"):
            delta = 0
        m = HUNK.match(line.rstrip("\n"))
        if not m:
            out.append(line)
            i += 1
            continue
        a, b = int(m[1]), int(m[2] if m[2] is not None else 1)
        body, i = [], i + 1
        while i < len(lines) and lines[i][:1] in "+- \\" and not lines[i].startswith(("+++ ", "--- ")):
            body.append(lines[i])
            i += 1
        d = sum(1 for l in body if l.startswith("+"))
        # git's -U0 rule: an empty side names the line before it
        c = a + delta + (1 if b == 0 else 0) - (1 if d == 0 else 0)
        out.append(f"@@ -{a},{b} +{c},{d} @@{m[3]}\n")
        out.extend(body)
        delta += d - b
    return "".join(out)


def blob(repo, ref, path):
    r = subprocess.run(
        ["git", "-C", repo, "rev-parse", "-q", "--verify", f"{ref}:{path}"], capture_output=True, text=True
    )
    return r.stdout.strip() or None


def staged(repo, path):
    out = git(repo, "ls-files", "-s", "--", path)
    return out.split()[1] if out else None


def adds_only(cur, old, new):
    base = pathlib.Path(old).read_bytes().splitlines(keepends=True)
    # An empty base, a file each side adds, would pass as additions and stage a mix of the versions.
    return bool(base) and all(
        op in ("equal", "insert")
        for side in (cur, new)
        for op, *_ in difflib.SequenceMatcher(
            None, base, pathlib.Path(side).read_bytes().splitlines(keepends=True), autojunk=False
        ).get_opcodes()
    )


def sync_index(repo, base, commit, paths):
    """The shared index takes each committed path at HEAD, merged with what another session staged there."""
    left = []
    for path in paths:
        old, new, cur = blob(repo, base, path), blob(repo, commit, path), staged(repo, path)
        if cur == new:
            continue
        if new is None:
            if cur in (old, None):
                git(repo, "update-index", "--force-remove", "--", path)
            else:
                left.append(path)
            continue
        mode = git(repo, "ls-tree", commit, "--", path).split()[0]
        if cur in (old, None):
            put = new
        else:
            with tempfile.TemporaryDirectory() as d:
                files = []
                for name, sha in (("cur", cur), ("old", old), ("new", new)):
                    p = pathlib.Path(d) / name
                    p.write_bytes(
                        subprocess.run(
                            ["git", "-C", repo, "cat-file", "blob", sha], capture_output=True, check=True
                        ).stdout
                        if sha
                        else b""
                    )
                    files.append(str(p))
                merged = subprocess.run(["git", "merge-file", "-p", *files], capture_output=True)
                if merged.returncode and adds_only(*files):
                    # Both sides only add lines at one place, as two appends to a log do: keep both.
                    merged = subprocess.run(["git", "merge-file", "-p", "--union", *files], capture_output=True)
                if merged.returncode:
                    left.append(path)
                    continue
                put = (
                    subprocess.run(
                        ["git", "-C", repo, "hash-object", "-w", "--stdin"],
                        input=merged.stdout,
                        capture_output=True,
                        check=True,
                    )
                    .stdout.decode()
                    .strip()
                )
        git(repo, "update-index", "--add", "--cacheinfo", f"{mode},{put},{path}")
    return left


def commit_own(repo, patch, message, base=None):
    if found := problems(message):
        raise SystemExit("message refused: " + "; ".join(found))
    text = renumber(pathlib.Path(patch).read_text())
    base = base or git(repo, "rev-parse", "HEAD")
    gitdir = git(repo, "rev-parse", "--absolute-git-dir")
    fd, index = tempfile.mkstemp(prefix="commit-own-", suffix=".idx", dir=gitdir)
    os.close(fd)
    os.unlink(index)
    env = {**os.environ, "GIT_INDEX_FILE": index}
    with tempfile.NamedTemporaryFile("w", suffix=".msg", delete=False) as m:
        m.write(message + "\n")
    try:
        git(repo, "read-tree", base, env=env)
        git(repo, "apply", "--cached", "--unidiff-zero", "-", env=env, data=text)
        tree = git(repo, "write-tree", env=env)
        if tree == git(repo, "rev-parse", f"{base}^{{tree}}"):
            raise SystemExit("the patch changes nothing against HEAD")
        # the repo's own hooks run on the commit as git commit would run them
        git(repo, "hook", "run", "--ignore-missing", "pre-commit", env=env)
        git(repo, "hook", "run", "--ignore-missing", "commit-msg", "--", m.name, env=env)
        commit = git(repo, "commit-tree", tree, "-p", base, "-F", m.name)
    finally:
        pathlib.Path(index).unlink(missing_ok=True)
        pathlib.Path(m.name).unlink(missing_ok=True)
    # refuses when HEAD moved since base was read, so no other session's commit is undone
    git(repo, "update-ref", "-m", f"commit-own: {message.splitlines()[0]}", "HEAD", commit, base)
    paths = git(repo, "diff", "--name-only", base, commit).splitlines()
    try:
        left = sync_index(repo, base, commit, paths)
    except SystemExit as e:
        raise SystemExit(
            f"committed {commit[:8]} and moved HEAD to it, but the index step failed ({e}); repair with: git reset -q -- {' '.join(paths)}"
        )
    if left:
        print(
            f"the index of {', '.join(left)} still holds another session's staging that does not merge, and a commit of it would undo this commit there; merge it by hand and restage it",
            file=sys.stderr,
        )
    return commit


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo")
    p.add_argument("patch")
    p.add_argument("-m", "--message", action="append", required=True)
    a = p.parse_args()
    print(commit_own(a.repo, a.patch, "\n\n".join(a.message)))
