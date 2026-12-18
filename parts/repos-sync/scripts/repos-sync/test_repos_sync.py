"""Critical paths of repos-sync and its shared git checks, each on a throwaway repo. Run: uv run test_repos_sync.py"""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import gitops  # noqa: E402


def call(fn, *args):
    return getattr(gitops, fn)(*args)


class Repo:
    def __init__(self):
        self.root = pathlib.Path(tempfile.mkdtemp()).resolve()
        self.path = self.root / "repo"
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.path)], check=True)
        self("config", "user.email", "t@t")
        self("config", "user.name", "t")

    def __call__(self, *args, cwd=None):
        r = subprocess.run(["git", "-C", str(cwd or self.path), *args], capture_output=True, text=True, check=True)
        return r.stdout.strip()

    def commit(self, name, content, msg, cwd=None):
        p = pathlib.Path(cwd or self.path, name)
        p.write_bytes(content) if isinstance(content, bytes) else p.write_text(content)
        self("add", name, cwd=cwd)
        self("commit", "-qm", msg, cwd=cwd)
        return self("rev-parse", "HEAD", cwd=cwd)


class FastForward(unittest.TestCase):
    def setUp(self):
        self.r = Repo()
        self.a = self.r.commit("f", "a", "a")
        self.b = self.r.commit("f", "b", "b")

    def test_moves_a_branch_behind_its_target_and_one_checked_out_in_a_clean_worktree(self):
        self.r("branch", "plain", self.a)
        self.r("branch", "behind", self.a)
        self.r("worktree", "add", "-q", str(self.r.root / "wt"), "behind")
        self.assertEqual(call("ff_branch", str(self.r.path), "plain", self.b), "ok")
        self.assertEqual(call("ff_branch", str(self.r.path), "behind", self.b), "ok-worktree")
        self.assertEqual([self.r("rev-parse", "plain"), self.r("rev-parse", "behind")], [self.b, self.b])

    def test_never_moves_a_dirty_ahead_or_diverged_branch(self):
        self.r("branch", "back", self.a)
        self.r("worktree", "add", "-q", str(self.r.root / "wt"), "back")
        (self.r.root / "wt" / "f").write_text("dirt")
        self.r("branch", "side", self.a)
        self.r("checkout", "-q", "side")
        side = self.r.commit("g", "c", "c")
        self.r("checkout", "-q", "main")
        got = [
            call("ff_branch", str(self.r.path), b, t) for b, t in (("back", self.b), ("main", self.a), ("side", self.b))
        ]
        self.assertEqual(got, ["dirty", "ahead", "diverged"])
        self.assertEqual([self.r("rev-parse", x) for x in ("back", "main", "side")], [self.a, self.b, side])


class Push(unittest.TestCase):
    def test_pushes_a_fast_forward_and_never_forces_a_diverged_branch(self):
        r = Repo()
        remote = r.root / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
        a = r.commit("f", "a", "a")
        r("push", "-q", str(remote), "main", "main:side")
        b = r.commit("f", "b", "b")
        self.assertEqual(call("push_local", str(r.path), "main", str(remote), a), "pushed")
        r("checkout", "-q", "-b", "side", a)
        r("push", "-q", str(remote), "main:side", "--force")
        r.commit("f", "d", "d")
        self.assertEqual(call("push_local", str(r.path), "side", str(remote), b), "diverged")
        self.assertEqual([r("rev-parse", "main", cwd=remote), r("rev-parse", "side", cwd=remote)], [b, b])


class Landed(unittest.TestCase):
    def setUp(self):
        r = self.r = Repo()
        self.base = r.commit("f.py", "if x:\n    a()\n", "base")
        r("checkout", "-q", "-b", "a")
        self.a = r.commit("bin", b"\x00\x01one", "a")
        r("checkout", "-q", "-b", "b")
        self.b = r.commit("f.py", "if x:\n    a()\n    c()\n", "b")
        r("checkout", "-q", "main")
        r.commit("m", "m", "moved")
        r("cherry-pick", "-n", f"{self.base}..{self.a}")
        r("commit", "-qm", "a (#1)")
        self.sa = r("rev-parse", "HEAD")
        r("cherry-pick", "-n", f"{self.a}..{self.b}")
        r("commit", "-qm", "b (#2)")
        self.sb = r("rev-parse", "HEAD")

    def held(self, tip, merge):
        return call("contained", str(self.r.path), tip, merge)

    def test_a_stack_merged_branch_is_held_whole_by_its_squash_commit(self):
        self.assertEqual([self.held(self.a, self.sa), self.held(self.b, self.sb)], [True, True])

    def test_a_branch_with_anything_the_squash_lacks_is_not_held(self):
        r = self.r
        r("checkout", "-q", "-b", "extra", self.b)
        extra = r.commit("x", "x", "extra")
        r("checkout", "-q", "-b", "ws", self.b)
        ws = r.commit("f.py", "if x:\n    a()\nc()\n", "ws")
        cases = [(self.b, self.sa), (extra, self.sb), (ws, self.sb), (self.a, "-")]
        self.assertEqual([self.held(t, m) for t, m in cases], [False] * len(cases))

    def test_a_merge_driver_in_info_attributes_stops_the_check(self):
        (self.r.path / ".git" / "info" / "attributes").write_text("f.py merge=union\n")
        self.assertFalse(self.held(self.a, self.sa))

    def test_names_a_closed_unmerged_pr_and_local_commits_after_it(self):
        self.r("branch", "b-local", self.b)
        self.assertEqual(
            call("closed_pr", str(self.r.path), "b-local", [["b-local", self.b, "7"]]), "closed-unmerged #7"
        )
        got = call("closed_pr", str(self.r.path), "b-local", [["b-local", self.a, "6"]])
        self.assertEqual(got, "closed-unmerged #6, local commits after it")


class Worktrees(unittest.TestCase):
    def test_a_conflict_worktree_is_resolved_only_once_committed_clean_and_pushed(self):
        r = Repo()
        a = r.commit("f", "a", "a")
        b = r.commit("f", "b", "b")
        r("checkout", "-q", "-b", "pr", a)
        c = r.commit("f", "c", "c")
        wt = r.root / "wt"
        r("worktree", "add", "-q", "--detach", str(wt), c)
        subprocess.run(["git", "-C", str(wt), "merge", "-q", "--no-edit", b], capture_output=True)
        states = [call("resolved_wt", str(wt), c)]
        (wt / "f").write_text("resolved")
        r("add", "f", cwd=wt)
        r("commit", "-q", "--no-edit", cwd=wt)
        m = r("rev-parse", "HEAD", cwd=wt)
        states += [call("resolved_wt", str(wt), c), call("resolved_wt", str(wt), m)]
        self.assertEqual(states, ["pending", "pending", "resolved"])

    def test_nested_worktrees_and_node_modules_links_stop_reading_as_dirty(self):
        r = Repo()
        (r.path / "pw").mkdir()
        r.commit("pw/f", "a", "a")
        r("worktree", "add", "-q", ".worktrees/wt", "-b", "wt")
        (r.path / "pw" / "node_modules").mkdir()
        (r.path / ".worktrees/wt/pw/node_modules").symlink_to("../../../pw/node_modules")
        call("ignore_noise", str(r.path))
        call("ignore_noise", str(r.path))
        self.assertEqual(
            [r("status", "--porcelain"), r("status", "--porcelain", cwd=r.path / ".worktrees/wt")], ["", ""]
        )
        lines = (r.path / ".git/info/exclude").read_text().splitlines()
        self.assertEqual(len(lines), len(set(lines)))


FAKE_GH = r"""#!/bin/sh
case "$1 $2" in
  "auth token") exit 1 ;;
  "pr list") case "$*" in
    *--head*) h=; p=; for a in "$@"; do [ "$p" = --head ] && h=$a; p=$a; done
      body=$(printf '%s' "${HEADS:-{\}}" | jq -c --arg h "$h" '.[$h] // []') ;;
    *closed*) body="$CLOSED" ;;
    *) [ -n "$OPEN_FAILS" ] && exit 1; body="$OPEN" ;; esac ;;
  "pr view") body=$(printf '%s' "${VIEWS:-{\}}" | jq -c --arg n "$3" '.[$n]') ;;
  *) exit 1 ;;
esac
jq=.; prev=; for a in "$@"; do [ "$prev" = --jq ] && jq=$a; prev=$a; done
printf '%s' "$body" | jq -rc "$jq"
"""


class IgnoredWork(unittest.TestCase):
    def setUp(self):
        self.r = Repo()
        self.r.commit(".gitignore", "scripts/*\n!scripts/kept.py\nnode_modules/\n*.py[cod]\n", "base")
        (self.r.path / "scripts").mkdir()
        self.r.commit("scripts/kept.py", "x", "kept")

    def put(self, name, text="x"):
        p = self.r.path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def test_names_files_an_allowlist_rule_hides_even_in_a_folder_named_like_build_output(self):
        for name in ("scripts/new_test.py", "scripts/build/new_tool.py", "scripts/my dir/é.py"):
            self.put(name)
        self.assertEqual(
            sorted(call("ignored_work", str(self.r.path))),
            ["scripts/build/", "scripts/my dir/", "scripts/new_test.py"],
        )

    def test_passes_over_installs_and_bytecode_its_own_rules_name(self):
        self.put("node_modules/x/index.js")
        self.put("scripts/kept.pyc")
        self.put("app/node_modules/y.js")
        self.put("pkg/__pycache__/a.cpython-314.pyc")
        self.r.commit("app/a.py", "a", "app")
        self.assertEqual(call("ignored_work", str(self.r.path)), [])

    def test_passes_over_a_lambda_bundle_but_names_an_output_folder_a_person_may_fill(self):
        self.put("fn/.gitignore", "dist-lambda/\n")
        self.put("svc/.gitignore", "output/\n")
        self.r.commit("fn/.gitignore", "dist-lambda/\n", "fn")
        self.r.commit("svc/.gitignore", "output/\n", "svc")
        self.put("fn/dist-lambda/index.mjs")
        self.put("svc/tasks/replay/output/update.sql")
        self.assertEqual(call("ignored_work", str(self.r.path)), ["svc/tasks/replay/output/"])

    def test_passes_over_the_test_reports_folder_an_app_ignores(self):
        self.put("app/.gitignore", "/reports\n")
        self.r.commit("app/.gitignore", "/reports\n", "app")
        self.put("app/reports/coverage/index.html")
        self.assertEqual(call("ignored_work", str(self.r.path)), [])

    def test_passes_over_a_cache_that_ignores_itself_but_not_a_self_ignoring_work_folder(self):
        self.put("app/.ruff_cache/.gitignore", "# Automatically created by ruff.\n*\n")
        self.put("app/.ruff_cache/0.17.6/123")
        self.put("app/.ruff_cache/CACHEDIR.TAG")
        self.put("notes/.gitignore", "*\n")
        self.put("notes/plan.md")
        self.assertEqual(sorted(call("ignored_work", str(self.r.path))), ["notes/.gitignore", "notes/plan.md"])

    def test_passes_over_the_hooks_folder_husky_writes_on_install(self):
        self.put(".husky/_/.gitignore", "*\n")
        self.put(".husky/_/commit-msg")
        self.put("app/.husky/_/husky.sh")
        self.assertEqual(call("ignored_work", str(self.r.path)), [])

    def test_passes_over_a_tool_cache_an_allowlist_rule_hides(self):
        self.put("scripts/__pycache__/kept.cpython-314.pyc")
        self.put("scripts/.ruff_cache/CACHEDIR.TAG")
        self.assertEqual(call("ignored_work", str(self.r.path)), [])

    def test_a_user_setting_that_hides_untracked_files_hides_nothing(self):
        self.r("config", "status.showUntrackedFiles", "no")
        self.put("scripts/new_test.py")
        self.assertEqual(call("ignored_work", str(self.r.path)), ["scripts/new_test.py"])

    def test_a_folder_git_cannot_read_counts_as_work(self):
        self.assertEqual(call("ignored_work", str(self.r.root / "nowhere")), ["(git status failed)"])


class PruneRun(unittest.TestCase):
    def test_removes_only_a_clean_worktree_and_branches_whose_pr_merged(self):
        r = Repo()
        ws = r.root / "ws"
        (ws / "source").mkdir(parents=True)
        repo = ws / "source" / "repo"
        r.path.rename(repo)
        r.path = repo
        r("remote", "add", "origin", "https://github.com/o/r.git")
        base = r.commit("f", "a", "base")
        heads = {}
        for name in ("merged", "dirty", "after", "openpr", "local", "old", "pr-7"):
            r("checkout", "-q", "-b", name, base)
            heads[name] = r.commit(name, name, name)
        r("checkout", "-q", "after")
        r.commit("late", "late", "late")
        r("checkout", "-q", "--detach", "pr-7")
        reviewed = r.commit("fixup", "fixup", "fixup")
        r("checkout", "-q", "main")
        for name in ("merged", "dirty"):
            r("worktree", "add", "-q", str(r.root / f"wt-{name}"), name)
        (r.root / "wt-dirty" / "dirt").write_text("x")
        r("worktree", "add", "-q", "--detach", str(r.root / "det-local"), heads["local"])
        r("worktree", "add", "-q", "--detach", str(r.root / "det-merged"), heads["merged"])
        merged = [
            {
                "headRefName": n,
                "headRefOid": heads[n],
                "number": i,
                "mergedAt": "2026-11-30",
                "mergeCommit": {"oid": heads[n]},
            }
            for i, n in enumerate(("merged", "dirty", "after", "openpr"))
        ]
        bindir = r.root / "bin"
        bindir.mkdir()
        (bindir / "gh").write_text(FAKE_GH)
        (bindir / "gh").chmod(0o755)
        env = {
            **os.environ,
            "PATH": f"{bindir}:{os.environ['PATH']}",
            "CLOSED": json.dumps(merged),
            "OPEN": json.dumps([{"headRefName": "openpr"}]),
            "HEADS": json.dumps({"old": [{**merged[0], "headRefName": "old", "headRefOid": heads["old"]}]}),
            "VIEWS": json.dumps(
                {"7": {"headRefOid": reviewed, "mergeCommit": {"oid": reviewed}, "mergedAt": "2026-10-20"}}
            ),
        }
        cmd = ["uv", "run", "-q", str(HERE / "repos_sync.py"), "prune", "--yes"]
        failed = subprocess.run(cmd, cwd=ws, env={**env, "OPEN_FAILS": "1"}, capture_output=True, text=True)
        self.assertEqual(failed.stdout.strip(), "source/repo: gh pr list failed, skipped")
        self.assertTrue((r.root / "wt-merged").exists())
        res = subprocess.run(cmd, cwd=ws, env=env, capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        left = set(r("for-each-ref", "--format=%(refname:short)", "refs/heads/").split())
        self.assertEqual(left, {"main", "dirty", "after", "openpr", "local"})
        self.assertFalse((r.root / "wt-merged").exists())
        self.assertEqual([(r.root / "det-local").exists(), (r.root / "det-merged").exists()], [True, False])
        self.assertTrue((r.root / "wt-dirty" / "dirt").exists())
        self.assertIn("kept: after(commits-after-merge)", res.stdout)
        self.assertIn("local(unpushed, no merged PR)", res.stdout)

    def test_keeps_a_merged_worktree_whose_new_files_only_an_ignore_rule_hides(self):
        r = Repo()
        ws = r.root / "ws"
        (ws / "source").mkdir(parents=True)
        repo = ws / "source" / "repo"
        r.path.rename(repo)
        r.path = repo
        r("remote", "add", "origin", "https://github.com/o/r.git")
        base = r.commit(".gitignore", "scripts/*\n!scripts/kept.py\n", "base")
        heads = {}
        for name in ("work", "deps"):
            r("checkout", "-q", "-b", name, base)
            heads[name] = r.commit(name, name, name)
            r("checkout", "-q", "main")
            r("worktree", "add", "-q", str(r.root / f"wt-{name}"), name)
        (r.root / "wt-work" / "scripts").mkdir()
        (r.root / "wt-work" / "scripts" / "new_test.py").write_text("unsaved work")
        (r.root / "wt-deps" / "node_modules").mkdir()
        (r.root / "wt-deps" / "node_modules" / "x.js").write_text("installed")
        r("worktree", "add", "-q", "--detach", str(r.root / "det-work"), heads["work"])
        (r.root / "det-work" / "scripts").mkdir()
        (r.root / "det-work" / "scripts" / "draft.py").write_text("unsaved work")
        merged = [
            {
                "headRefName": n,
                "headRefOid": heads[n],
                "number": i,
                "mergedAt": "2026-12-07",
                "mergeCommit": {"oid": heads[n]},
            }
            for i, n in enumerate(("work", "deps"))
        ]
        bindir = r.root / "bin"
        bindir.mkdir()
        (bindir / "gh").write_text(FAKE_GH)
        (bindir / "gh").chmod(0o755)
        env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "CLOSED": json.dumps(merged), "OPEN": "[]"}
        cmd = ["uv", "run", "-q", str(HERE / "repos_sync.py"), "prune", "--yes"]
        res = subprocess.run(cmd, cwd=ws, env=env, capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual((r.root / "wt-work" / "scripts" / "new_test.py").read_text(), "unsaved work")
        self.assertIn("work", r("for-each-ref", "--format=%(refname:short)", "refs/heads/").split())
        self.assertFalse((r.root / "wt-deps").exists(), "an install alone is no work")
        self.assertEqual((r.root / "det-work" / "scripts" / "draft.py").read_text(), "unsaved work")


FAKE_GH_VIEW = r"""#!/bin/sh
case "$1 $2" in
  "auth token") exit 1 ;;
  "pr view") printf '%s' "$META" | jq -rc "${JQ:-.}" ;;
  *) exit 1 ;;
esac
"""


class UpdateRun(unittest.TestCase):
    def setUp(self):
        r = self.r = Repo()
        home = r.root / "home"
        self.repo = home / "workspace" / "w" / "source" / "r"
        self.repo.parent.mkdir(parents=True)
        self.bare = r.root / "github.com" / "o" / "r.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.bare)], check=True)
        r.path.rename(self.repo)
        r.path = self.repo
        r("remote", "add", "origin", str(self.bare))
        r("config", f"url.{self.bare}.insteadOf", "https://github.com/o/r.git")
        r.commit("f", "base\n", "base")
        r("push", "-q", "origin", "main")
        r("checkout", "-q", "-b", "feat")
        r.commit("g", "feat\n", "feat")
        r("push", "-q", "origin", "feat")
        r("checkout", "-q", "main")
        bindir = r.root / "bin"
        bindir.mkdir()
        (bindir / "gh").write_text(FAKE_GH_VIEW)
        (bindir / "gh").chmod(0o755)
        meta = {"number": 5, "state": "OPEN", "headRefName": "feat", "baseRefName": "main", "isCrossRepository": False}
        meta |= {"headRepositoryOwner": {"login": "o"}, "headRepository": {"name": "r"}}
        self.tmp = r.root / "tmp"
        self.tmp.mkdir()
        self.env = {
            **os.environ,
            "HOME": str(home),
            "TMPDIR": str(self.tmp),
            "PATH": f"{bindir}:{os.environ['PATH']}",
            "META": json.dumps(meta),
        }

    def update(self):
        url = "https://github.com/o/r/pull/5"
        cmd = ["uv", "run", "-q", str(HERE / "repos_sync.py"), "update", url]
        res = subprocess.run(cmd, cwd=self.r.root, env=self.env, capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout

    def remote(self, ref):
        return self.r("rev-parse", ref, cwd=self.bare)

    def test_merges_the_base_into_a_pr_head_that_lacks_it_and_pushes_it(self):
        main = self.r.commit("h", "new on main\n", "main moves")
        self.r("push", "-q", "origin", "main")
        out = self.update()
        self.assertIn("OK   https://github.com/o/r/pull/5: merged main into feat, pushed", out)
        self.assertTrue(
            subprocess.run(["git", "-C", str(self.bare), "merge-base", "--is-ancestor", main, "feat"]).returncode == 0
        )

    def test_a_conflicting_merge_pushes_nothing_and_keeps_its_worktree(self):
        self.r("checkout", "-q", "feat")
        self.r.commit("f", "feat side\n", "feat edits f")
        self.r("push", "-q", "origin", "feat")
        self.r("checkout", "-q", "main")
        self.r.commit("f", "main side\n", "main edits f")
        self.r("push", "-q", "origin", "main")
        before = self.remote("feat")
        out = self.update()
        self.assertIn("CONFLICT https://github.com/o/r/pull/5:", out)
        self.assertEqual(self.remote("feat"), before)
        self.assertTrue((self.tmp / "pr-update" / "o-r-5").is_dir())

    def test_a_resolved_conflict_worktree_holding_ignored_notes_is_kept(self):
        self.test_a_conflicting_merge_pushes_nothing_and_keeps_its_worktree()
        wt = self.tmp / "pr-update" / "o-r-5"
        (wt / "f").write_text("both\n")
        self.r("add", "f", cwd=wt)
        self.r("commit", "-q", "--no-edit", cwd=wt)
        self.r("push", "-q", str(self.bare), "HEAD:refs/heads/feat", cwd=wt)
        (self.repo / ".git" / "info" / "exclude").write_text("notes.txt\n")
        (wt / "notes.txt").write_text("unsaved work")
        out = self.update()
        self.assertIn("conflict resolved and pushed", out)
        self.assertEqual((wt / "notes.txt").read_text(), "unsaved work")


class Board(unittest.TestCase):
    def test_a_workspace_board_with_no_qboard_fails_and_says_so(self):
        import contextlib
        import io

        import repos_sync

        ws = pathlib.Path(tempfile.mkdtemp())
        (ws / ".workspace/board").mkdir(parents=True)
        out, cwd, path = io.StringIO(), os.getcwd(), os.environ["PATH"]
        try:
            os.chdir(ws)
            os.environ["PATH"] = "/usr/bin:/bin"
            with contextlib.redirect_stdout(out):
                code = repos_sync.board()
        finally:
            os.chdir(cwd)
            os.environ["PATH"] = path
        self.assertEqual(code, 1)
        self.assertIn("qboard is not on the PATH", out.getvalue())


if __name__ == "__main__":
    unittest.main()
