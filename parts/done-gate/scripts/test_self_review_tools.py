#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Critical paths of diff-mutants.py, port-diff.py, diff-callers.py and review-threads.py. Run: uv run scripts/test_self_review_tools.py"""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
BASE_SRC = "def next_delay(attempt):\n    return 2 ** attempt\n"
CAPPED = (
    "def next_delay(attempt, limit=5):\n"
    "    if attempt > limit:\n"
    "        raise ValueError(attempt)\n"
    "    return 2 ** attempt\n"
)
WEAK = "import unittest\nfrom backoff import next_delay\n\nclass T(unittest.TestCase):\n    def test_doubles(self):\n        self.assertEqual(next_delay(3), 8)\n"
STRONG = (
    WEAK
    + "\n    def test_refuses_past_the_limit(self):\n        with self.assertRaises(ValueError):\n            next_delay(6)\n\n    def test_takes_the_limit(self):\n        self.assertEqual(next_delay(5), 32)\n"
)
TEST_CMD = f"{sys.executable} -m unittest discover -s tests -t ."


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def tool(name, repo, *args):
    return subprocess.run([sys.executable, str(HERE / name), *args], cwd=repo, capture_output=True, text=True)


def repo_with(files_before, files_after):
    repo = pathlib.Path(tempfile.mkdtemp())
    git(repo, "init", "-q", "-b", "main")
    for path, text in files_before.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
    git(repo, "add", "-A")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
    for path, text in files_after.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
    return repo


class DiffMutants(unittest.TestCase):
    def setUp(self):
        before = {"backoff.py": BASE_SRC, "tests/__init__.py": "", "tests/test_backoff.py": WEAK}
        self.repo = repo_with(before, {"backoff.py": CAPPED})

    def run_mutants(self):
        return tool("diff-mutants.py", self.repo, "--base", "HEAD", "--test", TEST_CMD)

    def test_a_guard_no_test_turns_red_on_is_reported_as_surviving(self):
        p = self.run_mutants()
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("backoff.py:2", p.stdout)
        self.assertIn("survived", p.stdout)

    def test_a_guard_its_tests_pin_kills_every_mutant(self):
        (self.repo / "tests/test_backoff.py").write_text(STRONG)
        p = self.run_mutants()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_prose_in_a_docstring_or_a_comment_is_never_mutated(self):
        (self.repo / "tests/test_backoff.py").write_text(STRONG)
        documented = CAPPED.replace(
            "limit=5):\n",
            'limit=5):\n    """True past the limit raises.\n    True up to it doubles."""\n    # True for every caller\n',
        )
        (self.repo / "backoff.py").write_text(documented)
        p = self.run_mutants()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotRegex(p.stdout, r"backoff\.py:[234] ")

    def test_with_no_base_the_branch_since_origin_main_is_mutated(self):
        git(self.repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "cap")
        p = tool("diff-mutants.py", self.repo, "--test", TEST_CMD)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("backoff.py:2", p.stdout)

    def test_a_file_with_crlf_endings_is_restored_byte_for_byte(self):
        crlf = CAPPED.replace("\n", "\r\n").encode()
        (self.repo / "backoff.py").write_bytes(crlf)
        p = self.run_mutants()
        self.assertIn("survived", p.stdout, p.stderr)
        self.assertEqual((self.repo / "backoff.py").read_bytes(), crlf)

    def test_an_edit_made_during_the_run_is_kept(self):
        edit = f'{sys.executable} -c \'p = "backoff.py"; s = open(p).read(); ">=" in s and open(p, "a").write("# mine\\n")\''
        p = tool("diff-mutants.py", self.repo, "--base", "HEAD", "--test", edit)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("backoff.py", p.stderr)
        self.assertTrue((self.repo / "backoff.py").read_text().endswith("# mine\n"))
        tool("diff-mutants.py", self.repo, "--restore")
        self.assertTrue((self.repo / "backoff.py").read_text().endswith("# mine\n"))

    def test_the_repo_root_as_path_mutates_the_whole_change(self):
        p = tool("diff-mutants.py", self.repo, "--base", "HEAD", "--test", TEST_CMD, ".")
        self.assertIn("backoff.py:2", p.stdout, p.stderr)

    def test_a_repo_that_diffs_with_no_prefix_is_read(self):
        git(self.repo, "config", "diff.noprefix", "true")
        p = self.run_mutants()
        self.assertIn("backoff.py:2", p.stdout, p.stderr)

    def test_with_no_base_and_no_remote_the_working_tree_is_mutated(self):
        p = tool("diff-mutants.py", self.repo, "--test", TEST_CMD)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("backoff.py:2", p.stdout)

    def test_the_code_is_restored_after_the_run(self):
        self.run_mutants()
        self.assertEqual((self.repo / "backoff.py").read_text(), CAPPED)
        self.assertEqual((self.repo / "tests/test_backoff.py").read_text(), WEAK)

    def test_a_rust_change_mutates_its_guards_and_leaves_its_inline_tests_alone(self):
        rust = (
            "pub fn cap(n: u32, max: u32) -> u32 {\n"
            "    if let Some(x) = n.checked_mul(2) {\n"
            "        return x;\n"
            "    }\n"
            "    if over(n, max) {\n"
            "        return max;\n"
            "    }\n"
            "    if n > max { max } else { n }\n"
            "}\n"
            "\n"
            "#[cfg(test)]\n"
            "mod tests {\n"
            "    #[test]\n"
            "    fn caps() {\n"
            "        assert_eq!(super::cap(9, 5) == 5, true);\n"
            "    }\n"
            "}\n"
        )
        repo = repo_with({"src/lib.rs": "pub fn cap(n: u32) -> u32 {\n    n\n}\n"}, {"src/lib.rs": rust})
        p = tool("diff-mutants.py", repo, "--base", "HEAD", "--test", "true", "src")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("src/lib.rs:5 | negated if", p.stdout)
        self.assertIn("src/lib.rs:8 | > -> >=", p.stdout)
        self.assertNotRegex(p.stdout, r"src/lib\.rs:(2|1[0-7]) ")
        self.assertEqual((repo / "src/lib.rs").read_text(), rust)

    def test_a_lone_call_statement_is_dropped_and_a_call_inside_an_expression_is_not(self):
        after = {
            "app.py": "def save(store, x):\n    store.append(x)\n    if x:\n        notify(x)\n    log(\n        store.pop()\n    )\n",
            "app.ts": "export async function pay(req) {\n  await propagatePaymentDetails(req);\n  this.audit?.record(req);\n"
            "  const x = f(req);\n  return f(\n    g(req)\n  );\n}\n",
            "lib.rs": "pub fn run(n: u32) -> u32 {\n    notify(n);\n    double(n)\n}\n",
        }
        repo = repo_with({path: "" for path in after}, after)
        p = tool("diff-mutants.py", repo, "--base", "HEAD", "--test", f"{sys.executable} -m py_compile app.py")
        for line in ("app.py:2", "app.py:4", "app.ts:2", "app.ts:3", "lib.rs:2"):
            self.assertIn(f"{line} | dropped call | survived", p.stdout, p.stderr)
        self.assertNotRegex(p.stdout, r"app\.py:[5-7] |app\.ts:[4-7] |lib\.rs:3 ")
        self.assertIn("6 mutants, 6 survived", p.stdout)
        self.assertEqual({path: (repo / path).read_text() for path in after}, after)

    def test_the_code_is_restored_when_a_mutant_hangs(self):
        mutated = '"raise" not in s or ">=" in s'
        hang = f"{sys.executable} -c 'import time; s = open(\"backoff.py\").read(); time.sleep(30 * ({mutated}))'"
        p = tool("diff-mutants.py", self.repo, "--base", "HEAD", "--test", hang, "--timeout", "1")
        self.assertIn("timeout", p.stdout)
        self.assertEqual((self.repo / "backoff.py").read_text(), CAPPED)

    def test_a_second_run_started_beside_a_live_one_is_refused_and_the_code_comes_back(self):
        slow = f"{sys.executable} -c 'import time; time.sleep(2)'"
        cmd = [sys.executable, str(HERE / "diff-mutants.py"), "--base", "HEAD", "--test", slow]
        first = subprocess.Popen(cmd, cwd=self.repo, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(0.5)
        second = subprocess.run(cmd, cwd=self.repo, capture_output=True, text=True)
        out, err = first.communicate(timeout=120)
        self.assertIn("another run", second.stderr)
        self.assertIn("2 mutants, 2 survived", out, err)
        self.assertEqual((self.repo / "backoff.py").read_text(), CAPPED)

    def test_the_code_is_restored_when_the_run_is_stopped(self):
        mutated = '"raise" not in s or ">=" in s'
        hang = f"{sys.executable} -c 'import time; s = open(\"backoff.py\").read(); time.sleep(30 * ({mutated}))'"
        cmd = [sys.executable, str(HERE / "diff-mutants.py"), "--base", "HEAD", "--test", hang, "--timeout", "60"]
        p = subprocess.Popen(cmd, cwd=self.repo, stdout=subprocess.PIPE, text=True)
        self.assertIn("mutants;", p.stdout.readline())
        time.sleep(1)
        p.terminate()
        p.wait(timeout=10)
        self.assertEqual((self.repo / "backoff.py").read_text(), CAPPED)


class PortDiff(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp())
        (self.dir / "old.sh").write_text('printf "%s\\n" "$1" > out.txt; echo "got $1"\n')
        (self.dir / "cases.txt").write_text("hello\n'two words'\n")

    def run_port(self, new_py):
        (self.dir / "new.py").write_text(new_py)
        old, new = f"sh {self.dir / 'old.sh'}", f"{sys.executable} {self.dir / 'new.py'}"
        return tool("port-diff.py", self.dir, "--old", old, "--new", new, "--cases", str(self.dir / "cases.txt"))

    def test_a_port_that_behaves_the_same_passes(self):
        same = "import sys\nopen('out.txt', 'w').write(sys.argv[1] + '\\n')\nprint('got', sys.argv[1])\n"
        p = self.run_port(same)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_a_port_that_prints_other_text_is_reported(self):
        other = "import sys\nopen('out.txt', 'w').write(sys.argv[1] + '\\n')\nprint('got:', sys.argv[1])\n"
        p = self.run_port(other)
        self.assertEqual(p.returncode, 1)
        self.assertIn("stdout", p.stdout)

    def test_a_port_that_leaves_another_tree_is_reported(self):
        base = "import os, sys\nopen('out.txt', 'w').write(sys.argv[1] + '\\n')\nprint('got', sys.argv[1])\n"
        for label, extra, key in (
            ("folder", "os.mkdir('d')\n", "d"),
            ("mode", "os.chmod('out.txt', 0o755)\n", "out.txt"),
        ):
            with self.subTest(label):
                p = self.run_port(base + extra)
                self.assertEqual(p.returncode, 1, p.stdout)
                self.assertIn(key, p.stdout)

    def test_a_port_that_writes_another_file_content_is_reported(self):
        other = "import sys\nopen('out.txt', 'w').write(sys.argv[1])\nprint('got', sys.argv[1])\n"
        p = self.run_port(other)
        self.assertEqual(p.returncode, 1)
        self.assertIn("out.txt", p.stdout)


class DiffCallers(unittest.TestCase):
    def test_the_callers_of_a_changed_and_a_removed_function_are_listed(self):
        before = {
            "lib.py": "def charge(amount):\n    return amount\n\n\ndef refund(amount):\n    return -amount\n\n\ndef legacy():\n    pass\n",
            "app.py": "from lib import charge, refund\n\ncharge(5)\nrefund(2)\n",
        }
        after = "def charge(amount):\n    return amount * 2\n\n\ndef unused_helper():\n    return 1\n"
        repo = repo_with(before, {"lib.py": after})
        p = tool("diff-callers.py", repo, "--base", "HEAD")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("app.py:3", p.stdout)
        self.assertIn("app.py:4", p.stdout)
        self.assertIn("unused_helper (changed in lib.py): 0 references", p.stdout)
        self.assertIn("legacy (removed in lib.py): 0 references", p.stdout)

    def test_a_caller_beside_a_latin1_text_file_is_listed(self):
        repo = repo_with({"lib.py": "def charge(amount):\n    return amount\n", "app.py": "charge(5)\n"}, {})
        (repo / "notes.txt").write_bytes("charge f\xfcr Kunden\n".encode("latin-1"))
        (repo / "lib.py").write_text("def charge(amount):\n    return amount * 2\n")
        p = tool("diff-callers.py", repo, "--base", "HEAD")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("app.py:1", p.stdout)

    def test_the_callers_of_a_changed_typescript_method_are_listed(self):
        cls = "export class Fee {\n  amount(x: number): number {\n    return x;\n  }\n}\n"
        fn = "export function vat(x: number) {\n  return x;\n}\n"
        repo = repo_with(
            {"fee.ts": cls, "vat.ts": fn, "use.ts": "export function total(f) {\n  return f.amount(3);\n}\nvat(1);\n"},
            {"fee.ts": cls.replace("x;", "x * 2;"), "vat.ts": fn.replace("x;", "x * 2;")},
        )
        p = tool("diff-callers.py", repo, "--base", "HEAD")
        self.assertIn("use.ts:2", p.stdout, p.stderr)
        self.assertIn("use.ts:4", p.stdout, p.stderr)

    def test_the_callers_of_a_changed_rust_function_are_listed(self):
        fn = "pub fn vat(x: u32) -> u32 {\n    x\n}\n"
        repo = repo_with({"src/vat.rs": fn, "src/main.rs": "fn main() {\n    vat(1);\n}\n"}, {})
        (repo / "src/vat.rs").write_text("pub(crate) fn vat(x: u32) -> u32 {\n    x * 2\n}\n")
        p = tool("diff-callers.py", repo, "--base", "HEAD")
        self.assertIn("src/main.rs:2", p.stdout, p.stderr)


def pull(created, added, first_commenters):
    threads = [{"comments": {"nodes": [{"author": {"login": who}}]}} for who in first_commenters]
    return {"additions": added, "createdAt": created + "T09:00:00Z", "reviewThreads": {"nodes": threads}}


def page(pulls, count, then=None):
    info = {"hasNextPage": bool(then), "endCursor": then}
    return {"data": {"search": {"issueCount": count, "pageInfo": info, "nodes": pulls}}}


class ReviewThreads(unittest.TestCase):
    """review-threads.py against a stand-in `gh` that answers each cursor from a saved page, or fails."""

    def run_with(self, pages, fails=False):
        folder = pathlib.Path(tempfile.mkdtemp())
        (folder / "pages.json").write_text(json.dumps(pages))
        gh = folder / "gh"
        gh.write_text(
            f"#!{sys.executable}\nimport json, sys\n"
            f"if {fails}: sys.exit('gh: no network')\n"
            "cursor = next((a[2:] for a in sys.argv if a.startswith('c=')), '')\n"
            f"print(json.dumps(json.load(open({str(folder / 'pages.json')!r}))[cursor]))\n"
        )
        gh.chmod(0o755)
        env = {**os.environ, "PATH": f"{folder}{os.pathsep}{os.environ['PATH']}"}
        cmd = [sys.executable, str(HERE / "review-threads.py"), "acme", "--since", "2026-11-01"]
        return subprocess.run(cmd, capture_output=True, text=True, env=env)

    def test_the_bots_threads_per_1000_added_lines_by_month_and_by_iso_week_across_pages(self):
        first = [pull("2026-11-02", 600, ["coderabbitai", "a-person"])]
        second = [pull("2026-11-30", 400, ["coderabbitai", "coderabbitai"]), pull("2026-12-01", 0, [])]
        p = self.run_with({"": page(first, 3, then="p2"), "p2": page(second, 3)})
        self.assertEqual(p.returncode, 0, p.stderr)
        lines = p.stdout.splitlines()
        self.assertIn("2026-11 | 2 | 1000 | 3 | 3.0", lines)
        self.assertIn("2026-W49 | 2 | 400 | 2 | 5.0", lines)
        self.assertIn("2026-12 | 1 | 0 | 0 | 0.0", lines)

    def test_a_failed_gh_call_ends_the_run_with_its_error_and_no_figures(self):
        p = self.run_with({}, fails=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no network", p.stderr)
        self.assertEqual(p.stdout, "")

    def test_more_results_than_github_lists_is_refused_and_exactly_that_many_is_read(self):
        over = self.run_with({"": page([pull("2026-11-02", 600, [])], 1001)})
        self.assertNotEqual(over.returncode, 0)
        self.assertIn("--since", over.stderr)
        self.assertEqual(over.stdout, "")
        at = self.run_with({"": page([pull("2026-11-02", 600, [])], 1000)})
        self.assertEqual(at.returncode, 0, at.stderr)


if __name__ == "__main__":
    unittest.main()
