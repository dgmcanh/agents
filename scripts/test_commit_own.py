# /// script
# requires-python = ">=3.14"
# ///
"""Self-check of commit-own.py on scratch repos: uv run scripts/test_commit_own.py"""

import importlib.util
import pathlib
import subprocess
import tempfile

spec = importlib.util.spec_from_file_location("commit_own", pathlib.Path(__file__).with_name("commit-own.py"))
co = importlib.util.module_from_spec(spec)
spec.loader.exec_module(co)
MSG = "docs: note the release day\n\nCo-Authored-By: Claude <noreply@anthropic.com>"


def sh(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=True).stdout


def repo(tmp):
    r = str(tmp / "r")
    subprocess.run(["git", "init", "-q", r], check=True)
    sh(r, "config", "user.name", "t")
    sh(r, "config", "user.email", "t@t")
    (tmp / "r" / "f").write_text("".join(f"{i}\n" for i in range(1, 21)))
    (tmp / "r" / "g").write_text("g\n")
    sh(r, "add", "-A")
    sh(r, "commit", "-qm", "init")
    return r


def edit(r, line, text):
    p = pathlib.Path(r) / "f"
    lines = p.read_text().splitlines()
    lines[line - 1] = text
    p.write_text("\n".join(lines) + "\n")


def own_patch(r, tmp, keep):
    """git diff HEAD -U0 with every hunk but the one holding `keep` dropped."""
    head, *hunks = sh(r, "diff", "HEAD", "-U0", "--", "f").split("\n@@")
    mine = [h for h in hunks if keep in h]
    p = tmp / "own.patch"
    p.write_text(head + "".join("\n@@" + h for h in mine).rstrip("\n") + "\n")
    return p


def case(name, fn):
    with tempfile.TemporaryDirectory() as d:
        fn(pathlib.Path(d))
    print("ok", name)


def foreign_unstaged(tmp):
    r = repo(tmp)
    edit(r, 2, "2-foreign")
    edit(r, 18, "18-mine")
    co.commit_own(r, own_patch(r, tmp, "18-mine"), MSG)
    head = sh(r, "show", "HEAD:f")
    assert "18-mine" in head and "2-foreign" not in head, head
    assert "2-foreign" in (tmp / "r" / "f").read_text()
    assert sh(r, "diff", "--cached").strip() == "", "the shared index still differs from HEAD"


def foreign_staged(tmp):
    r = repo(tmp)
    edit(r, 2, "2-foreign")
    sh(r, "add", "f")
    edit(r, 18, "18-mine")
    co.commit_own(r, own_patch(r, tmp, "18-mine"), MSG)
    assert "2-foreign" not in sh(r, "show", "HEAD:f")
    assert "2-foreign" in sh(r, "diff", "--cached"), "the other session's staging was lost"
    assert "18-mine" not in sh(r, "diff", "--cached")


def near_hunks(tmp):
    r = repo(tmp)
    edit(r, 10, "10-mine")
    edit(r, 12, "12-foreign")
    co.commit_own(r, own_patch(r, tmp, "10-mine"), MSG)
    head = sh(r, "show", "HEAD:f")
    assert "10-mine" in head and "12-foreign" not in head, head


def head_moved(tmp):
    r = repo(tmp)
    edit(r, 18, "18-mine")
    p = own_patch(r, tmp, "18-mine")
    base = sh(r, "rev-parse", "HEAD").strip()
    (tmp / "r" / "g").write_text("g\nother\n")
    sh(r, "commit", "-qm", "other", "--only", "--", "g")
    try:
        co.commit_own(r, p, MSG, base=base)
    except SystemExit as e:
        assert "update-ref" in str(e), e
    else:
        raise AssertionError("a commit on a moved HEAD went through")
    assert "other" in sh(r, "show", "HEAD:g"), "the other session's commit was undone"


def bad_message(tmp):
    r = repo(tmp)
    edit(r, 18, "18-mine")
    try:
        co.commit_own(r, own_patch(r, tmp, "18-mine"), "note the release day\n\nwith a body")
    except SystemExit as e:
        assert "message refused" in str(e), e
    else:
        raise AssertionError("a message git-guard refuses went through")


def foreign_insert_above(tmp):
    r = repo(tmp)
    f = pathlib.Path(r) / "f"
    lines = f.read_text().splitlines()
    lines[18:18] = ["MINE"]
    lines[0:0] = ["x1", "x2", "x3"]
    f.write_text("\n".join(lines) + "\n")
    co.commit_own(r, own_patch(r, tmp, "MINE"), MSG)
    head = sh(r, "show", "HEAD:f").splitlines()
    assert head[18] == "MINE" and head[17] == "18" and "x1" not in head, head
    assert sh(r, "diff", "--cached").strip() == ""


def repeated_line(tmp):
    r = repo(tmp)
    f = pathlib.Path(r) / "f"
    lines = [str(i) for i in range(1, 16)]
    lines[9] = lines[12] = "}"
    f.write_text("\n".join(lines) + "\n")
    sh(r, "commit", "-qam", "braces")
    lines[9] = "};"
    lines[0:0] = ["x1", "x2", "x3"]
    f.write_text("\n".join(lines) + "\n")
    co.commit_own(r, own_patch(r, tmp, "};"), MSG)
    head = sh(r, "show", "HEAD:f").splitlines()
    assert head[9] == "};" and head[12] == "}", head


def new_file_beside_foreign_staging(tmp):
    r = repo(tmp)
    edit(r, 2, "2-foreign")
    sh(r, "add", "f")
    (tmp / "r" / "n").write_text("new\n")
    sh(r, "add", "n")
    p = tmp / "own.patch"
    p.write_text(sh(r, "diff", "HEAD", "-U0", "--", "n"))
    co.commit_own(r, p, MSG)
    assert sh(r, "show", "HEAD:n") == "new\n"
    assert "2-foreign" in sh(r, "diff", "--cached"), "the other session's staging was lost"
    assert "n" not in sh(r, "diff", "--cached", "--name-only").split()


def hook_refuses(tmp):
    r = repo(tmp)
    hook = tmp / "r" / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    edit(r, 18, "18-mine")
    head = sh(r, "rev-parse", "HEAD")
    try:
        co.commit_own(r, own_patch(r, tmp, "18-mine"), MSG)
    except SystemExit as e:
        assert "pre-commit" in str(e), e
    else:
        raise AssertionError("a commit the pre-commit hook refuses went through")
    assert sh(r, "rev-parse", "HEAD") == head


def index_locked_after_commit(tmp):
    r = repo(tmp)
    edit(r, 18, "18-mine")
    real = co.sync_index

    def locked(*a):
        raise SystemExit("index.lock exists")

    co.sync_index = locked
    try:
        co.commit_own(r, own_patch(r, tmp, "18-mine"), MSG)
    except SystemExit as e:
        assert "moved HEAD" in str(e) and "git reset -q -- f" in str(e), e
    else:
        raise AssertionError("a failed index step was silent")
    finally:
        co.sync_index = real


def foreign_staged_insert_at_same_place(tmp):
    r = repo(tmp)
    f = tmp / "r" / "f"
    f.write_text(f.read_text() + "21-foreign\n")
    sh(r, "add", "f")
    f.write_text(f.read_text() + "22-mine\n")
    p = tmp / "own.patch"
    p.write_text("diff --git a/f b/f\n--- a/f\n+++ b/f\n@@ -20,0 +21 @@\n+22-mine\n")
    co.commit_own(r, p, MSG)
    head = sh(r, "show", "HEAD:f")
    assert "22-mine" in head and "21-foreign" not in head, head
    cached = sh(r, "diff", "--cached")
    assert "+21-foreign" in cached, "the other session's staging was lost"
    assert "-22-mine" not in cached, "a commit of the shared index would undo this commit"


def both_add_the_same_new_file(tmp):
    r = repo(tmp)
    n = tmp / "r" / "n"
    n.write_text("v: foreign\nshared\n")
    sh(r, "add", "n")
    p = tmp / "own.patch"
    p.write_text(
        "diff --git a/n b/n\nnew file mode 100644\n--- /dev/null\n+++ b/n\n@@ -0,0 +1,2 @@\n+v: mine\n+shared\n"
    )
    co.commit_own(r, p, MSG)
    assert sh(r, "show", "HEAD:n") == "v: mine\nshared\n"
    assert "v: mine" not in sh(r, "show", ":n"), "two versions of one file were mixed in the shared index"


def line_endings_changed_on_one_side(tmp):
    r = repo(tmp)
    f = tmp / "r" / "f"
    lines = f.read_text().splitlines()
    f.write_text("\r\n".join(lines) + "\r\n21-foreign\r\n")
    sh(r, "add", "f")
    p = tmp / "own.patch"
    p.write_text("diff --git a/f b/f\n--- a/f\n+++ b/f\n@@ -20,0 +21 @@\n+22-mine\n")
    co.commit_own(r, p, MSG)
    staged = [line.strip() for line in sh(r, "show", ":f").splitlines()]
    assert staged.count("2") == 1, "unchanged lines doubled in the shared index"


def trailers_as_second_m(tmp):
    r = repo(tmp)
    edit(r, 18, "18-mine")
    p = own_patch(r, tmp, "18-mine")
    script = pathlib.Path(__file__).with_name("commit-own.py")
    out = subprocess.run(
        ["uv", "run", str(script), r, str(p), "-m", "docs: w", "-m", "Co-Authored-By: C <c@c>"],
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0, out.stderr
    assert "Co-Authored-By: C <c@c>" in sh(r, "log", "-1", "--format=%B")


for name, fn in [
    ("another session's unstaged hunk stays out", foreign_unstaged),
    ("another session's staged hunk stays out and staged", foreign_staged),
    ("hunks within the context lines split", near_hunks),
    ("a moved HEAD refuses the commit", head_moved),
    ("git-guard's message check applies", bad_message),
    ("another session's lines inserted above shift nothing", foreign_insert_above),
    ("a repeated line takes the edit at its own place", repeated_line),
    ("a new file keeps another session's staging", new_file_beside_foreign_staging),
    ("a failing pre-commit hook refuses the commit", hook_refuses),
    ("a failed index step names the commit and the repair", index_locked_after_commit),
    ("trailers as a second -m reach the message", trailers_as_second_m),
    ("another session's staged lines at the same place keep both", foreign_staged_insert_at_same_place),
    ("a new file both sessions add is never mixed", both_add_the_same_new_file),
    ("a line-ending change is no pure addition", line_endings_changed_on_one_side),
]:
    case(name, fn)
