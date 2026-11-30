#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Critical paths of dod-gate.py: its refusals, its pass-throughs and its Stop block. Run: uv run hooks/tests/test_dod_gate.py"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid

HOOK = os.environ.get("HOOK") or str(pathlib.Path(__file__).resolve().parents[1] / "dod-gate.py")
STATE = tempfile.mkdtemp()
DOC = "| C1.1 | a | b | 7 | {} |"
SOURCE = "/Users/x/alteos"


def tearDownModule():
    shutil.rmtree(STATE, ignore_errors=True)


def run(payload):
    """The hook's exit code, stdout and stderr; its once-per-session state lives in a folder of this run."""
    env = {**os.environ, "TMPDIR": STATE}
    p = subprocess.run([sys.executable, HOOK], input=json.dumps(payload), capture_output=True, text=True, env=env)
    return p.returncode, p.stdout, p.stderr


def bash(command, session=None, **extra):
    return {
        "session_id": session or uuid.uuid4().hex,
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": command},
        **extra,
    }


def edit(old, new, session=None):
    ti = {"file_path": "/x/plan.md", "old_string": old, "new_string": new}
    return {
        "session_id": session or uuid.uuid4().hex,
        "hook_event_name": "PreToolUse",
        "tool_name": "Edit",
        "tool_input": ti,
    }


def row(kind, **content):
    return json.dumps({"type": kind, "message": content})


USER = row("user", role="user", content="build it")
RESULT = row("user", role="user", content=[{"type": "tool_result", "tool_use_id": "x", "content": "ok"}])
META = json.dumps(
    {"type": "user", "isMeta": True, "message": {"role": "user", "content": "<system-reminder>x</system-reminder>"}}
)


def say(text):
    return row("assistant", content=[{"type": "text", "text": text}])


def use(name, **inp):
    return row("assistant", content=[{"type": "tool_use", "name": name, "input": inp}])


def stop(rows, session=None, **extra):
    """The Stop hook's verdict, block or pass, for a transcript of rows."""
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", dir=STATE, delete=False) as f:
        f.write("\n".join(rows) + "\n")
    data = {"session_id": session or uuid.uuid4().hex, "hook_event_name": "Stop", "stop_hook_active": False}
    code, out, _ = run({**data, "transcript_path": f.name, **extra})
    assert code == 0
    return "block" if '"decision": "block"' in out else "pass"


def after_shell(command):
    return stop([USER, use("Bash", command=command), say("Done.")])


class Push(unittest.TestCase):
    def test_a_push_that_sets_an_upstream_is_refused_once(self):
        for command in (
            "git push -u origin b",
            "cd /x && git push -q --set-upstream origin b 2>&1 | tail -2",
            "h=$(git push -u origin b)",
            "timeout 60 git push -u origin b",
            "git push \\\n  -u origin b",
        ):
            with self.subTest(command):
                sid = uuid.uuid4().hex
                code, _, err = run(bash(command, sid))
                self.assertEqual(code, 2)
                self.assertIn("nothing in this call ran", err.lower())
                self.assertEqual(run(bash(command, sid))[0], 0)

    def test_a_refusal_is_scoped_to_its_target(self):
        sid = uuid.uuid4().hex
        for command in (
            "cd /r1 && gh pr create --title a",
            "cd /r2 && gh pr create --title b",
            "cd /r1 && git push -u origin HEAD",
            "cd /r2 && git push -u origin HEAD",
        ):
            with self.subTest(command):
                self.assertEqual(run(bash(command, sid, cwd="/"))[0], 2)

    def test_a_push_that_loses_no_work_passes(self):
        for command in (
            "git push origin b",
            "git push -q 2>&1 | tail -2",
            "git push origin --delete b",
            "git push -u origin :b",
        ):
            with self.subTest(command):
                self.assertEqual(run(bash(command))[0], 0)

    def test_a_pull_request_create_ready_or_body_edit_is_refused(self):
        for command in (
            "gh pr create --title t --body b",
            "git push -u origin b && gh pr create --repo o/r --head b",
            "gh pr ready 101 -R o/r",
            "gh pr edit 3672 -R o/r --body-file b.md",
            "gh pr edit 3672 --title t",
        ):
            with self.subTest(command):
                self.assertEqual(run(bash(command))[0], 2)

    def test_text_that_only_names_a_push_or_pull_request_call_passes(self):
        for command in (
            "gh pr edit 3672 --add-label x",
            "gh pr create --help | head -3",
            "git log -S'Bash(gh pr create:*)' --format=%h",
            "echo 'run $(git push -u origin b) later'",
            "cat > n.md <<'EOF'\ngit push -u origin b\nEOF",
        ):
            with self.subTest(command):
                self.assertEqual(run(bash(command))[0], 0)


class Commit(unittest.TestCase):
    def commit(self, command, cwd=SOURCE, transcript=None, session=None):
        extra = {"cwd": cwd, "transcript_path": "/nonexistent/t.jsonl"}
        if transcript is not None:
            path = pathlib.Path(STATE, uuid.uuid4().hex + ".jsonl")
            path.write_text(transcript + "\n")
            extra["transcript_path"] = str(path)
        return run(bash(command, session, **extra))

    def test_a_commit_in_a_source_repo_without_manual_test_is_refused_once(self):
        other = use("Skill", skill="test-design")
        for label, command, cwd in (
            ("worktree", "git -C .workspace/.wt/sm-1 commit -m 'fix(a): b'", SOURCE),
            ("cd into a repo", "cd source/payment && git add a.ts && git commit -m 'fix(a): b'", SOURCE),
            ("cwd in a repo", "git commit -m 'fix(a): b'", "/Users/x/self/source/monorepo"),
            ("option before commit", "git -c user.name=t -C .workspace/.wt/sm-1 commit -m a", SOURCE),
            ("worktree in a variable", "W=/Users/x/alteos/.workspace/.wt/sm-1; git -C $W commit -m a", SOURCE),
            ("second commit of two", "git add -A && git commit -m x; git -C source/pay commit -m a", SOURCE),
        ):
            with self.subTest(label):
                sid = uuid.uuid4().hex
                code, _, err = self.commit(command, cwd, other, sid)
                self.assertEqual(code, 2)
                self.assertIn("nothing in this call ran", err.lower())
                self.assertEqual(self.commit(command, cwd, other, sid)[0], 0)

    def test_a_commit_passes_when_the_session_loaded_manual_test(self):
        command = "git -C .workspace/.wt/sm-1 commit -m 'fix(a): b'"
        for label, transcript in (
            ("skill loaded", use("Skill", skill="manual-test")),
            ("typed by the user", row("user", role="user", content="<command-name>/manual-test</command-name>")),
        ):
            with self.subTest(label):
                self.assertEqual(self.commit(command, transcript=transcript)[0], 0)

    def test_a_commit_outside_a_source_repo_passes(self):
        other = use("Skill", skill="test-design")
        for label, command, cwd in (
            ("workspace repo", "git add .workspace/board/board.db && git commit -m 'chore(a): b'", SOURCE),
            ("agents repo", "git -C /Users/x/agents commit -m 'chore(a): b'", "/Users/x/agents"),
            ("commit only in a heredoc", "cat > n.md <<'EOF'\ngit commit -m x\nEOF", "/Users/x/self/source/monorepo"),
        ):
            with self.subTest(label):
                self.assertEqual(self.commit(command, cwd, other)[0], 0)

    def test_a_commit_with_no_transcript_to_read_passes(self):
        self.assertEqual(self.commit("git -C .workspace/.wt/sm-1 commit -m 'fix(a): b'")[0], 0)


class StatusRows(unittest.TestCase):
    def test_pass_with_no_evidence_is_refused(self):
        code, _, err = run(edit(DOC.format(""), DOC.format("pass") + " |"))
        self.assertEqual(code, 2)
        self.assertIn("no evidence", err)

    def test_pass_with_evidence_is_allowed(self):
        self.assertEqual(run(edit(DOC.format(""), DOC.format("pass") + " c1.txt |"))[0], 0)

    def test_a_defect_set_to_verified_with_an_empty_last_cell_is_refused(self):
        old, new = "| D-9 | C1 | cli | x | y | fixed | |", "| D-9 | C1 | cli | x | y | verified | |"
        code, _, err = run(edit(old, new))
        self.assertEqual(code, 2)
        self.assertIn("empty last cell", err)


class Stop(unittest.TestCase):
    EDIT = use("Edit", file_path="/x/a.rs")

    def test_a_done_claim_after_unchecked_code_work_blocks_once(self):
        rows, sid = [USER, self.EDIT, RESULT, say("It is done and all tests pass.")], uuid.uuid4().hex
        self.assertEqual(stop(rows, sid), "block")
        self.assertEqual(stop(rows, stop_hook_active=True), "pass")
        self.assertEqual(stop(rows, sid), "pass")

    def test_a_check_or_a_tester_after_the_edit_passes(self):
        for label, call in (
            ("test run", use("Bash", command="cargo test > t.log 2>&1")),
            ("python test file under uv", use("Bash", command="uv run hooks/tests/test_wire.py 2>&1 | tail -3")),
            ("python test file on the pinned interpreter", use("Bash", command='python3.14 "$HOME"/x/test_targets.py')),
            ("python test file with a package", use("Bash", command="uv run --with requests x/test_y.py")),
            ("unittest module", use("Bash", command="python3.14 -m unittest discover hooks/tests")),
            ("tester", use("Agent", subagent_type="tester", prompt="run the cases")),
        ):
            with self.subTest(label):
                self.assertEqual(stop([USER, self.EDIT, RESULT, call, say("It is done.")]), "pass")

    def test_running_a_python_script_that_is_not_a_test_is_no_check(self):
        for command in (
            "uv run scripts/repos-sync/repos_sync.py prune",
            "python3.14 wire.py ../alteos",
            "uv run test-notes.md",
            "python3.14 -c 'print(1)' test_x.py",
            "python3.14 x/test_x.py.bak",
            "python3.14 -m unittest.mock",
        ):
            with self.subTest(command):
                self.assertEqual(
                    stop([USER, self.EDIT, RESULT, use("Bash", command=command), say("It is done.")]), "block"
                )

    def test_a_doc_edit_or_a_claim_outside_the_head_passes(self):
        asks = say(
            "**Size:** S, item x, building.\n\nThe patch is written.\n\n**Tested:** not yet.\n\n1. Say done; I start."
        )
        self.assertEqual(stop([USER, use("Edit", file_path="/x/a.md"), say("The doc is fixed.")]), "pass")
        self.assertEqual(stop([USER, self.EDIT, RESULT, asks]), "pass")

    def test_a_done_claim_in_the_answer_line_blocks(self):
        text = "**Size S** · item x\n\nThe parser is fixed.\n\n**Tested:** b\n\n1. Keep c?"
        self.assertEqual(stop([USER, self.EDIT, say("x")], last_assistant_message=text), "block")

    def test_a_meta_row_does_not_end_the_turn(self):
        self.assertEqual(stop([USER, self.EDIT, RESULT, META, say("It is done.")]), "block")

    def test_a_shell_write_to_a_code_file_counts_as_work(self):
        py = "python3 - <<'EOF'\n{}\nEOF"
        for label, command in (
            ("redirect", "echo x > src/a.ts"),
            ("tee", "echo x | tee -a src/a.ts"),
            ("heredoc", "cat > src/a.ts <<'EOF'\nx\nEOF"),
            ("sed -i", "sed -i '' 's/a/b/' src/a.ts"),
            ("sed -i through a variable", "F=src/a.ts; sed -i '' 's/a/b/' $F"),
            ("sed -i in bash -c", 'bash -c \'sed -i "" "s/a/b/" src/a.ts\''),
            ("python -c", "python3 -c \"open('src/a.ts','w').write('x')\""),
            ("python stdin script", py.format("open('src/a.ts','w')")),
            ("python path known at run time", py.format("import sys\nopen(sys.argv[1],'w').write('see src/a.ts')")),
            ("python path built by join", py.format("from pathlib import Path\n(Path('src')/'a.ts').write_text('x')")),
        ):
            with self.subTest(label):
                self.assertEqual(after_shell(command), "block")

    def test_a_shell_write_to_a_doc_or_scratch_file_is_not_code_work(self):
        py = "python3 - <<'EOF'\n{}\nEOF"
        for label, command in (
            ("doc redirect", "echo x >> notes.md"),
            ("scratch script", "echo x > /private/tmp/scratchpad/a.sh"),
            ("sed -i on a doc naming code", "sed -i '' 's/x/see src\\/a.ts/' notes.md"),
            ("python doc write naming code", py.format("open('n.md','w').write('see src/a.ts')")),
            (
                "python doc path built by join",
                py.format("import pathlib\np = pathlib.Path('board') / 'n.md'\np.write_text('fixed in a.service.ts')"),
            ),
            ("python read of code", py.format("print(open('src/a.ts').read())")),
        ):
            with self.subTest(label):
                self.assertEqual(after_shell(command), "pass")


if __name__ == "__main__":
    unittest.main()
