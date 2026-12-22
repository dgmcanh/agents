"""Critical paths of run.py, on a fake claude that answers in stream-json."""

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

RUN = Path(__file__).with_name("run.py")
FAKE = textwrap.dedent(
    """\
    import json, pathlib, subprocess, sys
    prompt = sys.argv[sys.argv.index("-p") + 1]
    say = lambda d: print(json.dumps(d))
    if "<defect>" in prompt:
        defect = prompt.split("<defect>")[1].split("</defect>")[0]
        report = prompt.split("<report>")[1].split("</report>")[0]
        verdict = "no verdict" if "garbage" in defect else "found" if defect.split(": ")[1] in report else "missed"
        say({"result": f"<why>checked</why><result>{verdict}</result>" if verdict != "no verdict" else "I cannot tell"})
        sys.exit(0)
    if prompt.endswith("die"):
        sys.exit(1)
    if prompt == "out of budget":
        say({"type": "result", "subtype": "error_max_budget_usd", "total_cost_usd": 3})
        sys.exit(0)
    if prompt.startswith("skill:"):
        for name in prompt[6:].split(","):
            use = {"name": "Read", "input": {}} if name == "read" else {"name": "Skill", "input": {"skill": name}}
            say({"type": "assistant", "message": {"content": [{"type": "tool_use", **use}]}})
        say({"type": "result", "subtype": "error_max_turns", "total_cost_usd": 0.5})
        sys.exit(0)
    if prompt == "write binary":
        pathlib.Path("blob.txt").write_bytes(b"latin \\x95 byte\\n")
    if prompt in ("edit", "edit and commit", "write binary"):
        pathlib.Path("a.txt").write_text("changed\\n")
        pathlib.Path("new.txt").write_text("new\\n")
    if prompt == "edit and commit":
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "work"], check=True)
        subprocess.run(["git", "add", "new.txt"], check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "new"], check=True)
    md = pathlib.Path("CLAUDE.md").read_text()
    say({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Edit", "input": {"file_path": "a.txt"}}]}})
    say({"type": "result", "subtype": "success", "result": md, "total_cost_usd": 0.25, "num_turns": 2})
    """
)
CHECK = textwrap.dedent(
    """\
    import json, pathlib, sys
    work, run = pathlib.Path(sys.argv[1]), json.loads(pathlib.Path(sys.argv[2]).read_text())
    ok = (work / "a.txt").read_text() == "changed\\n"
    print("a.txt changed" if ok else "a.txt untouched")
    sys.exit(0 if ok else 1)
    """
)


class RunTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "claude").write_text(f"#!{sys.executable}\n" + FAKE)
        (self.tmp / "claude").chmod(0o755)
        (self.tmp / "rules.md").write_text("rule one\n@.claude/parts/core/rules/core.md\n")
        self.env = dict(os.environ, EVAL_CLAUDE=str(self.tmp / "claude"))

    def case(self, name, ask, setup=None):
        d = self.tmp / "cases" / name
        (d / "fixture").mkdir(parents=True)
        (d / "fixture" / "a.txt").write_text("old\n")
        (d / "case.toml").write_text(f'ask = "{ask}"\nclaude_md = ["../../rules.md"]\n')
        (d / "check.py").write_text(CHECK)
        if setup:
            (d / "setup.sh").write_text(setup)
        return d

    def run_py(self, *args, cwd=None):
        return subprocess.run([sys.executable, str(RUN), *args], capture_output=True, text=True, env=self.env, cwd=cwd)

    def test_a_case_passes_on_the_rules_file_without_its_imports(self):
        self.case("good", "edit")
        p = self.run_py("cases", str(self.tmp / "cases"), "--out", str(self.tmp / "out"), "--runs", "2")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("| good | 2 of 2 | 100% | ok |", p.stdout)
        run = json.loads((self.tmp / "out" / "good" / "1.json").read_text())
        self.assertEqual(run["reply"], "rule one\n")
        self.assertEqual([t["name"] for t in run["tools"]], ["Edit"])
        self.assertEqual(run["status"], ["M\ta.txt", "A\tnew.txt"])

    def test_a_session_reads_the_case_s_copy_of_a_part_never_the_live_one(self):
        (self.tmp / "rules.md").write_text("read ~/.handbook/parts/p/docs/d.md\n")
        setup = "mkdir -p .claude/parts/p && echo 'see ~/.handbook/parts/p/x.md' > .claude/parts/p/d.md\n"
        d = self.case("copy", "edit", setup=setup)
        (d / "check.py").write_text(
            "import pathlib, sys\nt = (pathlib.Path(sys.argv[1]) / '.claude/parts/p/d.md').read_text()\n"
            "print(t)\nsys.exit(t != 'see .claude/parts/p/x.md\\n')\n"
        )
        p = self.run_py("cases", str(d), "--out", str(self.tmp / "out"), "--runs", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        run = json.loads((self.tmp / "out" / "copy" / "1.json").read_text())
        self.assertEqual(run["reply"], "read .claude/parts/p/docs/d.md\n")

    def test_work_the_session_committed_still_counts_as_its_change(self):
        self.case("committed", "edit and commit")
        p = self.run_py("cases", str(self.tmp / "cases"), "--out", str(self.tmp / "out"), "--runs", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        run = json.loads((self.tmp / "out" / "committed" / "1.json").read_text())
        self.assertEqual(run["status"], ["M\ta.txt", "A\tnew.txt"])
        self.assertIn("+changed", run["diff"])

    def test_a_file_that_is_not_utf8_does_not_crash_the_run(self):
        self.case("binary", "write binary")
        p = self.run_py("cases", str(self.tmp / "cases"), "--out", str(self.tmp / "out"), "--runs", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        run = json.loads((self.tmp / "out" / "binary" / "1.json").read_text())
        self.assertIn("A\tblob.txt", run["status"])

    def test_a_timeout_that_cuts_a_multibyte_character_does_not_crash_the_run(self):
        slow = self.tmp / "slow"
        slow.write_text(
            f"#!{sys.executable}\nimport sys, time\nsys.stdout.buffer.write(b'\\xc3'); sys.stdout.flush(); time.sleep(30)\n"
        )
        slow.chmod(0o755)
        code = f"import sys; sys.path.insert(0, {str(RUN.parent)!r}); import run; run.CLAUDE = {str(slow)!r}; "
        code += "print(run.claude([], cwd=sys.argv[1], timeout=1)['stop'])"
        out = subprocess.run([sys.executable, "-c", code, str(self.tmp)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)

    def test_a_session_cut_off_before_it_finished_fails_a_leave_it_alone_case(self):
        d = self.case("cut", "out of budget")
        (d / "check.py").write_text("import sys\nprint('nothing changed')\nsys.exit(0)\n")
        p = self.run_py("cases", str(d), "--out", str(self.tmp / "out"), "--runs", "1")
        self.assertEqual(p.returncode, 1)
        self.assertIn("| cut | 0 of 1 | 100% | BELOW | the session stopped early: error_max_budget_usd |", p.stdout)

    def test_a_check_outside_the_harness_part_imports_checklib(self):
        d = self.case("lib", "edit")
        (d / "check.py").write_text("from checklib import done, work\ndone((work / 'a.txt').exists(), 'imported')\n")
        p = self.run_py("cases", str(d), "--out", str(self.tmp / "out"), "--runs", "1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("| lib | 1 of 1 | 100% | ok |", p.stdout)

    def test_a_path_with_no_cases_fails_instead_of_passing_empty(self):
        p = self.run_py("cases", str(self.tmp / "no-such-folder"), "--out", str(self.tmp / "out"))
        self.assertNotEqual(p.returncode, 0)

    def test_a_broken_setup_fails_its_own_case_and_the_rest_still_run(self):
        self.case("good", "edit")
        self.case("broken", "edit", setup="exit 3\n")
        p = self.run_py("cases", str(self.tmp / "cases"), "--out", str(self.tmp / "out"), "--runs", "1")
        self.assertEqual(p.returncode, 1)
        self.assertIn("| broken | 0 of 1 | 100% | BELOW | setup failed", p.stdout)
        self.assertIn("| good | 1 of 1 | 100% | ok |", p.stdout)

    def test_a_case_below_its_floor_fails_the_run(self):
        self.case("good", "edit")
        self.case("bad", "leave it")
        p = self.run_py("cases", str(self.tmp / "cases"), "--out", str(self.tmp / "out"), "--runs", "1")
        self.assertEqual(p.returncode, 1)
        self.assertIn("| bad | 0 of 1 | 100% | BELOW | a.txt untouched |", p.stdout)
        self.assertIn("| good | 1 of 1 | 100% | ok |", p.stdout)

    def test_files_the_setup_makes_are_not_counted_as_the_session_s_change(self):
        self.case("setup", "edit", setup="mkdir sub && git init -q sub && echo s > sub/f && echo sub/ > .gitignore\n")
        p = self.run_py("cases", "cases/setup", "--out", str(self.tmp / "out"), "--runs", "1", cwd=self.tmp)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        run = json.loads((self.tmp / "out" / "setup" / "1.json").read_text())
        self.assertEqual(run["status"], ["M\ta.txt", "A\tnew.txt"])

    def test_a_trigger_row_counts_only_the_skills_loaded_before_the_first_working_call(self):
        tsv = self.tmp / "t.tsv"
        rows = ["t1\tpark\tskill:park", "t2\t-park\tskill:board", "t3\t-park\tskill:park"]
        rows += [
            "t4\tticket-pick\tskill:ticket-read,ticket-pick",
            "t5\tpark\tskill:read,park",
            "t6\tpark\tskill:read,park\tBash",
            "t7\t-park\tskill:read,park",
        ]
        tsv.write_text("# id want prompt\n" + "\n".join(rows) + "\n")
        p = self.run_py("triggers", str(tsv), "--cwd", str(self.tmp), "--out", str(self.tmp / "out"))
        self.assertEqual(p.returncode, 1)
        self.assertIn("| t1 | 1 of 1 | 100% | ok |", p.stdout)
        self.assertIn("| t2 | 1 of 1 | 100% | ok |", p.stdout)
        self.assertIn("| t3 | 0 of 1 | 100% | BELOW | want -park, loaded park |", p.stdout)
        self.assertIn("| t4 | 1 of 1 | 100% | ok |", p.stdout)
        self.assertIn("| t5 | 0 of 1 | 100% | BELOW | want park, loaded none |", p.stdout)
        self.assertIn("| t6 | 1 of 1 | 100% | ok |", p.stdout)
        self.assertIn("| t7 | 0 of 1 | 100% | BELOW | want -park, loaded park |", p.stdout)

    def test_a_trigger_floor_below_every_run_lets_a_noisy_row_pass(self):
        tsv = self.tmp / "t.tsv"
        tsv.write_text("t1\tpark\tskill:read,park\n")
        args = ("triggers", str(tsv), "--cwd", str(self.tmp), "--out", str(self.tmp / "out"), "--runs", "2")
        self.assertEqual(self.run_py(*args).returncode, 1)
        self.assertEqual(self.run_py(*args, "--min-pass", "0").returncode, 0)

    def test_a_session_that_never_answers_fails_even_a_leave_it_alone_case(self):
        d = self.case("idle", "die")
        (d / "check.py").write_text("import sys\nprint('nothing changed')\nsys.exit(0)\n")
        tsv = self.tmp / "t.tsv"
        tsv.write_text("t1\t-park\tskill:die\n")
        p = self.run_py("cases", str(d), "--out", str(self.tmp / "out"), "--runs", "1")
        self.assertEqual(p.returncode, 1)
        self.assertIn("| idle | 0 of 1 | 100% | BELOW | the session gave no result |", p.stdout)
        p = self.run_py("triggers", str(tsv), "--cwd", str(self.tmp), "--out", str(self.tmp / "out2"))
        self.assertEqual(p.returncode, 1)
        self.assertIn("| t1 | 0 of 1 | 100% | BELOW | the session gave no result |", p.stdout)

    def review(self, expected, reply, toml=""):
        case = self.tmp / "rcase"
        case.mkdir(exist_ok=True)
        (case / "expected.md").write_text(expected)
        (case / "case.toml").write_text(toml)
        run = self.tmp / "1.json"
        run.write_text(json.dumps({"reply": reply}))
        code = f"import sys; sys.path.insert(0, {str(RUN.parents[2] / 'eval-kit' / 'lib')!r}); from judge import check_review; "
        code += f"check_review(__import__('pathlib').Path({str(case)!r}), '', {str(run)!r})"
        return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=self.env)

    def test_a_review_passes_when_it_finds_its_floor_of_logged_defects(self):
        expected = "- F1: credit written as DEBIT\n- F2: testOnly verifies nothing\n"
        p = self.review(expected, "index.ts:213 testOnly verifies nothing; invoice-db.ts:222 credit written as DEBIT")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        p = self.review(expected, "invoice-db.ts:222 credit written as DEBIT")
        self.assertEqual(p.returncode, 1)
        self.assertIn("found 1 of 2; missed F2", p.stdout)
        p = self.review(expected, "invoice-db.ts:222 credit written as DEBIT", toml="min_found = 1\n")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        p = self.review(expected, "nothing", toml="min_found = 1\n")
        self.assertEqual(p.returncode, 1)

    def test_a_judge_answer_with_no_verdict_never_passes(self):
        p = self.review("- F1: garbage\n", "anything", toml="min_found = 0\n")
        self.assertEqual(p.returncode, 1)
        self.assertIn("judge gave no verdict on 1", p.stdout)


if __name__ == "__main__":
    unittest.main()
