#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Critical paths of dod-gate.py: its refusals, its pass-throughs and its Stop block. Run: uv run hooks/tests/test_dod_gate.py"""

import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import uuid

HOOK = os.environ.get("HOOK") or str(pathlib.Path(__file__).resolve().parents[1] / "dod-gate.py")
STATE = tempfile.mkdtemp()
# a parts store whose part declares a check command, and one whose build.toml is broken
for part, text in (("sample", "checks = ['tally\\s+test']\n"), ("broken", "checks = ['(']\n")):
    pathlib.Path(STATE, ".handbook/parts", part).mkdir(parents=True)
    pathlib.Path(STATE, ".handbook/parts", part, "build.toml").write_text(text)
os.environ["HOME"] = STATE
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


def refused(tool, reason, at=None):
    """The tool result Claude Code writes when a PreToolUse hook's block reaches the model, at an ISO time if given."""
    content = f"PreToolUse:{tool} hook error: [python3.14 hook.py]: {reason}"
    r = {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": content}]}}
    return json.dumps({**r, "timestamp": at} if at else r)


def transcript(*rows):
    path = pathlib.Path(STATE, uuid.uuid4().hex + ".jsonl")
    path.write_text("\n".join(rows) + "\n")
    return str(path)


class HiddenRefusal(unittest.TestCase):
    """A once-refusal another hook's block hid from the model is given again, until it is shown after that refusal."""

    def calls(self):
        sm = {"cwd": SOURCE}
        edit = use("Edit", file_path="/w/src/a.ts", old_string="a", new_string="b")
        return (
            ("commit before manual-test", "git -C .workspace/.wt/sm-1 commit -m a", sm, [use("Skill", skill="x")]),
            ("push", "git push -u origin b", {"cwd": "/r1"}, [USER]),
            ("self-review walk", {"subagent_type": "reviewer", "prompt": "x"}, {}, [USER, edit]),
        )

    def run_call(self, command, extra, rows, sid, root):
        env_root = {"CLAUDE_PROJECT_DIR": root}
        payload = bash(command, sid, transcript_path=transcript(*rows), **extra)
        if isinstance(command, dict):
            payload.update(tool_name="Agent", tool_input=command)
        env = {**os.environ, "TMPDIR": STATE, **env_root}
        p = subprocess.run([sys.executable, HOOK], input=json.dumps(payload), capture_output=True, text=True, env=env)
        return p.returncode, p.stderr

    def test_each_path_repeats_until_shown(self):
        root = tempfile.mkdtemp(dir=STATE)
        pathlib.Path(root, ".workspace", "self-review").mkdir(parents=True)
        pathlib.Path(root, ".workspace", "self-review", "checklist.md").write_text("# c\n")
        for label, command, extra, rows in self.calls():
            with self.subTest(label):
                sid = uuid.uuid4().hex
                code, err = self.run_call(command, extra, rows, sid, root if "walk" in label else "/nonexistent")
                self.assertEqual(code, 2)
                hidden = rows + [refused("Bash", "No board item holds this branch")]
                self.assertEqual(self.run_call(command, extra, hidden, sid, root if "walk" in label else "/x")[0], 2)
                shown = hidden + [refused("Bash", err)]
                self.assertEqual(self.run_call(command, extra, shown, sid, root if "walk" in label else "/x")[0], 0)

    def test_a_delivery_before_this_refusal_does_not_count(self):
        sid = uuid.uuid4().hex
        code, err = self.run_call("git push -u origin c", {"cwd": "/r1"}, [USER], sid, "/x")
        self.assertEqual(code, 2)
        earlier = [USER, refused("Bash", err, at="2026-01-01T00:00:00Z")]
        self.assertEqual(self.run_call("git push -u origin c", {"cwd": "/r1"}, earlier, sid, "/x")[0], 2)

    def test_a_subagents_repeat_passes(self):
        sid = uuid.uuid4().hex
        args = ("git -C .workspace/.wt/sm-1 commit -m a", {"cwd": SOURCE, "agent_id": "a1"}, [USER], sid, "/x")
        self.assertEqual(self.run_call(*args)[0], 2)
        self.assertEqual(self.run_call(*args)[0], 0)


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


def load_hook():
    spec = importlib.util.spec_from_file_location("dod_gate", HOOK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ExpandVars(unittest.TestCase):
    expand = staticmethod(load_hook().expand_vars)

    def test_an_assignment_resolves_through_an_earlier_one(self):
        self.assertIn("> src/a.ts", self.expand("D=src; F=$D/a.ts; echo x > $F"))
        self.assertIn("> a/b.ts", self.expand("X=a; X=$X/b.ts; echo x > $X"))

    def test_a_self_or_cyclic_reference_stays_small(self):
        # each round squared a self-referencing value: 11 references took a hook past 75 GB
        for command in ("X=a" + "$X" * 6 + "; echo $X > f.py", "X=$Y$Y$Y; Y=$X$X$X; echo $X$Y > f.py"):
            with self.subTest(command):
                self.assertLess(len(self.expand(command)), 50 * len(command))

    def test_a_value_longer_than_a_path_stays_unexpanded(self):
        command = "A0=aaaa; " + "".join(f"A{n + 1}=$A{n}$A{n}; " for n in range(20)) + "echo x > $A20.py"
        out = self.expand(command)
        self.assertLessEqual(len(out), len(command) + command.count("$") * 4096)
        self.assertRegex(out, r"> \$\w+")


class PyTargets(unittest.TestCase):
    targets = staticmethod(load_hook().py_targets)

    def test_a_self_or_cyclic_name_resolves_to_its_literal(self):
        # sub(p, ...) passed p back to itself: each call was a branch, 600 s of hook per heredoc
        self_ref = "def sub(p, a):\n    open(p, 'w').write(a)\np = 'x.md'\n" + "sub(p, 'a')\n" * 40
        self.assertEqual(self.targets(self_ref), {"x.md"})
        cycle = "a = b = 'x.md'\nwhile c:\n    a = b\n    b = a\n    open(a, 'w')\n" + "    b = a\n" * 40
        self.assertEqual(self.targets(cycle), {"x.md"})

    def test_a_long_script_of_reused_names_resolves_in_time(self):
        calls = "".join(f"p = q / 'a{n}'\nq = p / 'b{n}'\nsub(p, q)\nsub(q, p)\n" for n in range(500))
        # CPU time: a busy machine stretches the clock's
        started = time.process_time()
        self.targets("def sub(p, q):\n    open(p, 'w')\n    sub(q / 'c', p)\nq = r\n" + calls)
        self.assertLess(time.process_time() - started, 2)

    def test_a_name_with_no_known_value_stays_unknown(self):
        self.assertEqual(self.targets("x = x\nopen(x, 'w')"), {None})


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
            ("own-hunk commit", "uv run ../agents/scripts/commit-own.py source/monorepo p.patch -m a", SOURCE),
            ("own-hunk commit from a repo", "uv run /x/agents/scripts/commit-own.py . p -m a", SOURCE + "/source/p"),
            ("own-hunk commit by python", "/usr/bin/python3 /x/commit-own.py source/m p -m a", SOURCE),
            ("own-hunk commit, uv option", 'uv run --with x "/x/commit-own.py" source/m p -m a', SOURCE),
            ("own-hunk commit, python option", "uv run python3 -I /x/commit-own.py source/m p -m a", SOURCE),
            ("own-hunk commit, message first", "uv run /x/commit-own.py -m 'fix: a b' source/m p", SOURCE),
            ("own-hunk commit under a prefix", "env X=1 /opt/homebrew/bin/uv run /x/commit-own.py source/m p", SOURCE),
            ("own-hunk commit, joined option", "uv run /x/commit-own.py --message=fix source/m /tmp/p", SOURCE),
            ("own-hunk commit, line break", "uv run /x/commit-own.py \\\n source/m p -m a", SOURCE),
            ("own-hunk commit, message with ;", 'uv run /x/commit-own.py -m "fix(a): b; c" source/m p', SOURCE),
            ("own-hunk commit, short option", "uv run /x/commit-own.py --mess 'a b' -m a > /tmp/l source/m p", SOURCE),
            ("own-hunk commit, message over lines", "uv run /x/commit-own.py -m 'fix: a\n\nb' source/m p", SOURCE),
            ("own-hunk commit, open quote after", "uv run /x/commit-own.py -m 'a b' source/m p && echo don't", SOURCE),
            ("own-hunk commit, # in message", "uv run /x/commit-own.py -m fix#1 source/m p", SOURCE),
            ("commit after a lint", "uv run ruff check /x/commit-own.py && git commit -m a", SOURCE + "/source/m"),
        ):
            with self.subTest(label):
                sid = uuid.uuid4().hex
                code, _, err = self.commit(command, cwd, other, sid)
                self.assertEqual(code, 2)
                self.assertIn("nothing in this call ran", err.lower())
                seen = other + "\n" + refused("Bash", err)
                self.assertEqual(self.commit(command, cwd, seen, sid)[0], 0)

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
            ("workspace repo", "git add .workspace/board/items && git commit -m 'chore(a): b'", SOURCE),
            ("agents repo", "git -C /Users/x/agents commit -m 'chore(a): b'", "/Users/x/agents"),
            ("own-hunk commit in the agents repo", "uv run scripts/commit-own.py . p -m a", "/Users/x/agents"),
            ("own-hunk script's help", "uv run /x/commit-own.py --help 2>&1 | head", "/Users/x/self/source/m"),
            ("own-hunk script linted", "uv run ruff check /x/commit-own.py && git status", "/Users/x/self/source/m"),
            ("own-hunk script read under timeout", "timeout 5 cat /x/commit-own.py source/m", SOURCE),
            ("own-hunk script read", "grep -n main /x/commit-own.py source/m", SOURCE),
            ("commit only in a heredoc", "cat > n.md <<'EOF'\ngit commit -m x\nEOF", "/Users/x/self/source/monorepo"),
            (
                "commit only in a second heredoc",
                "cat > a.md <<'A' && cat > b.md <<'B'\nx\nA\ngit commit -m x\nB",
                "/Users/x/self/source/monorepo",
            ),
        ):
            with self.subTest(label):
                self.assertEqual(self.commit(command, cwd, other)[0], 0)

    def test_a_commit_with_no_transcript_to_read_passes(self):
        self.assertEqual(self.commit("git -C .workspace/.wt/sm-1 commit -m 'fix(a): b'")[0], 0)


class TestFileWrite(unittest.TestCase):
    """A test file is written only after the session loaded test-design, which chooses its cases."""

    SPEC = "/Users/x/alteos/.workspace/.wt/sm-1/src/calls/row-calls.spec.ts"

    def write(self, tool="Edit", path=SPEC, transcript=None, session=None, **extra):
        transcript_path = "/nonexistent/t.jsonl"
        if transcript is not None:
            transcript_path = str(pathlib.Path(STATE, uuid.uuid4().hex + ".jsonl"))
            pathlib.Path(transcript_path).write_text(transcript + "\n")
        return run(
            {
                "session_id": session or uuid.uuid4().hex,
                "hook_event_name": "PreToolUse",
                "tool_name": tool,
                "tool_input": {"file_path": path, "old_string": "a", "new_string": "b", "content": "b"},
                "transcript_path": transcript_path,
                **extra,
            }
        )

    def test_a_test_file_write_without_test_design_is_refused_once(self):
        other = use("Skill", skill="manual-test")
        for tool, path in (
            ("Edit", self.SPEC),
            ("Write", "/w/apps/portal/src/Page.test.tsx"),
            ("MultiEdit", "/w/scripts/test_backup.py"),
            ("Write", "/w/apps/api/test/app.e2e-spec.ts"),
            ("Edit", "/w/crates/handbook-cli/tests/apply.rs"),
        ):
            with self.subTest(path):
                sid = uuid.uuid4().hex
                code, _, err = self.write(tool, path, other, sid)
                self.assertEqual(code, 2)
                self.assertIn("test-design", err)
                self.assertEqual(self.write(tool, path, other + "\n" + refused(tool, err), sid)[0], 0)

    def test_a_refusal_another_hook_hid_is_given_again(self):
        other, sid = use("Skill", skill="manual-test"), uuid.uuid4().hex
        code, _, err = self.write(transcript=other, session=sid)
        self.assertEqual(code, 2)
        hidden = other + "\n" + refused("Edit", "DPT-1 is size L, so its design note comes before the build")
        self.assertEqual(self.write(transcript=hidden, session=sid)[0], 2)
        self.assertEqual(self.write(transcript=hidden + "\n" + refused("Edit", err), session=sid)[0], 0)

    def test_the_refusal_text_outside_a_hook_block_is_not_a_delivery(self):
        other, sid = use("Skill", skill="manual-test"), uuid.uuid4().hex
        _, _, err = self.write(transcript=other, session=sid)
        read = row("user", role="user", content=[{"type": "tool_result", "tool_use_id": "x", "content": err}])
        self.assertEqual(self.write(transcript=other + "\n" + read, session=sid)[0], 2)

    def test_the_skill_named_in_quoted_text_is_not_a_load(self):
        quoted = row(
            "user",
            role="user",
            content=[
                {"type": "tool_result", "tool_use_id": "x", "content": "<command-name>/test-design</command-name>"}
            ],
        )
        self.assertEqual(self.write(transcript=quoted)[0], 2)

    def test_a_scratch_test_file_passes_and_keeps_the_refusal_for_the_real_one(self):
        other, sid = use("Skill", skill="manual-test"), uuid.uuid4().hex
        self.assertEqual(self.write("Write", "/private/tmp/probe/test_probe.py", other, sid)[0], 0)
        self.assertEqual(self.write(transcript=other, session=sid)[0], 2)

    def test_a_test_file_write_passes_when_the_session_loaded_test_design(self):
        for label, transcript in (
            ("skill loaded", use("Skill", skill="test-design")),
            ("typed by the user", row("user", role="user", content="<command-name>/test-design</command-name>")),
        ):
            with self.subTest(label):
                self.assertEqual(self.write(transcript=transcript)[0], 0)

    def test_what_is_not_a_test_file_write_passes(self):
        other = use("Skill", skill="manual-test")
        for label, tool, path, extra in (
            ("product code", "Edit", "/w/src/calls/http-invoke.adapter.ts", {}),
            ("reading a test file", "Read", self.SPEC, {}),
            ("a subagent's write", "Edit", self.SPEC, {"agent_id": "a1"}),
        ):
            with self.subTest(label):
                self.assertEqual(self.write(tool, path, other, **extra)[0], 0)

    def test_a_test_file_write_with_no_transcript_to_read_passes(self):
        self.assertEqual(self.write()[0], 0)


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
            ("test run", use("Bash", command="pytest > t.log 2>&1")),
            ("check a part declares", use("Bash", command="tally test > t.log 2>&1")),
            ("python test file under uv", use("Bash", command="uv run hooks/tests/test_dod_gate.py 2>&1 | tail -3")),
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
            "python3.14 scripts/commit-own.py ../alteos",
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
            ("python script in a second heredoc", "cat > n.md <<'A' && python3 - <<'B'\nx\nA\nopen('src/a.ts','w')\nB"),
            ("python script after an arithmetic shift", "n=$((1<<4)); python3 - <<'EOF'\nopen('src/a.ts','w')\nEOF"),
            ("python script past a line starting with the tag", "python3 - <<'A'\nA = 1\nopen('src/a.ts','w')\nA"),
            ("python stdin script with stderr joined", "python3 - 2>&1 <<'EOF'\nopen('src/a.ts','w')\nEOF"),
            ("python stdin script with output dropped", "python3 - &>/dev/null <<'EOF'\nopen('src/a.ts','w')\nEOF"),
            ("python stdin script with a quoted pipe", "python3 - 'a|b' <<'EOF'\nopen('src/a.ts','w')\nEOF"),
            (
                "python stdin script with a quoted semicolon",
                "uv run python - --sep ';' <<'EOF'\nopen('src/a.ts','w')\nEOF",
            ),
            ("python stdin script with a clobber redirect", "python3 - >| out.txt <<'EOF'\nopen('src/a.ts','w')\nEOF"),
            (
                "python script opened on a substitution's end line",
                "m=$(cat <<'EOF'\nnote\nEOF) && python3 - <<'B'\nopen('src/a.ts','w').write('x')\nB",
            ),
        ):
            with self.subTest(label):
                self.assertEqual(after_shell(command), "block")

    def test_a_python_stdin_script_with_a_substitution_among_its_arguments_counts_as_work(self):
        for prefix in (
            "python3 - $(ls src) <<PY",
            "uv run python - $(pwd)/src <<'PY'",
            "python3 - <(echo x) <<PY",
            "python3 - >(cat) <<PY",
            "python3 - ${x:-$(pwd)} <<PY",
        ):
            with self.subTest(prefix):
                self.assertEqual(after_shell(prefix + "\nopen('src/b.ts', 'w').write('y')\nPY"), "block")

    def test_a_write_after_a_heredoc_closed_inside_a_substitution_counts_as_work(self):
        tail = "\necho x > src/a.ts\ncat > n.md <<'EOF'\ny\nEOF"
        for label, command in (
            ("after a subshell", "(cd /tmp && ls); m=$(cat <<'EOF'\nnote\nEOF)" + tail),
            ("in backticks", "x=`cat <<'EOF'\nbody\nEOF`" + tail),
            ("in a process substitution", "diff <(cat <<'EOF'\nbody\nEOF) /dev/null" + tail),
            ("in a substitution opened on an earlier line", "x=$(\ncat <<'EOF'\nnote\nEOF)" + tail),
            ("sed -i after a cd into a repo", "cd /Users/x/repo && sed -i '' 's/a/b/' src/a.ts"),
            ("redirect after a cd out of scratch", "cd /private/tmp/scratchpad && cd /Users/x/repo && echo x > a.ts"),
            (
                "redirect after a pushd out of scratch",
                "cd /private/tmp/scratchpad && pushd /Users/x/repo && echo x > a.ts",
            ),
            (
                "redirect in a shell that leaves scratch",
                "cd /private/tmp/scratchpad && sh -c 'cd /Users/x/repo && echo x > a.ts'",
            ),
            ("redirect climbing out of scratch", "cd /private/tmp/scratchpad && echo x > ../src/a.ts"),
            (
                "redirect to a variable path after a cd into scratch",
                "cd /private/tmp/scratchpad && echo x > $HOME/a.ts",
            ),
            ("redirect after a cd that climbs out of tmp", "cd /tmp/.. && echo x > a.ts"),
            ("redirect after a chdir out of scratch", "cd /private/tmp/scratchpad && chdir /Users/x; echo x > a.ts"),
            ("sed -i run elsewhere by env -C", "cd /private/tmp/scratchpad && env -C /Users/x sed -i '' s/a/b/ a.ts"),
            (
                "redirect through a link out of scratch",
                "cd /private/tmp/scratchpad && ln -s /Users/x s && echo > s/a.ts",
            ),
            ("python script after a quoted ((", "echo '((1+2)*3)' | bc; python3 - <<'EOF'\nopen('src/a.ts','w')\nEOF"),
            ("python script under a quoted tag of any characters", "python3 - <<'PY!'\nopen('src/a.ts','w')\nPY!"),
            ("python script under an unquoted tag of any characters", "python3 - <<PY!\nopen('src/a.ts','w')\nPY!"),
            (
                "python script with a quoted pipe inside an option",
                "python3 - --exclude='*.ts|*.js' <<'EOF'\nopen('src/a.ts','w')\nEOF",
            ),
            (
                "python script with a quoted && inside an option",
                "uv run python - --where=\"a=1 && b=2\" <<'EOF'\nopen('src/a.ts','w')\nEOF",
            ),
            (
                "python script in a subshell opened as ((",
                "((cd src && ls) && python3 - <<'EOF'\nopen('src/a.ts','w')\nEOF\n)",
            ),
            (
                "python script whose body holds an earlier substitution's tag",
                "R=$(cat <<'EOF'\n/x\nEOF)\npython3 - <<'PY'\nopen('src/a.ts','w').write('''\ncat <<EOF\nhi\nEOF\n''')\nPY",
            ),
            (
                "python script in a substitution with a quoted paren on its line",
                "out=$(python3 - <<'EOF' 2>&1 | grep -v \")\"\nopen('src/a.ts','w')\nEOF\n)",
            ),
        ):
            with self.subTest(label):
                self.assertEqual(after_shell(command), "block")

    def test_a_shell_write_to_a_doc_or_scratch_file_is_not_code_work(self):
        py = "python3 - <<'EOF'\n{}\nEOF"
        for label, command in (
            ("doc redirect", "echo x >> notes.md"),
            ("scratch script", "echo x > /private/tmp/scratchpad/a.sh"),
            ("sed -i after a cd into scratch", "cd /private/tmp/s/scratchpad && sed -i '' 's/a/b/' drag.swift"),
            ("redirect after a cd into scratch", "cd /private/tmp/s/scratchpad && cat > mon.swift <<'EOF'\nx\nEOF"),
            ("sed -i on a doc naming code", "sed -i '' 's/x/see src\\/a.ts/' notes.md"),
            ("python doc write naming code", py.format("open('n.md','w').write('see src/a.ts')")),
            (
                "python doc path built by join",
                py.format("import pathlib\np = pathlib.Path('notes') / 'n.md'\np.write_text('fixed in a.service.ts')"),
            ),
            ("python read of code", py.format("print(open('src/a.ts').read())")),
            (
                "notes heredoc after a python stdin script on one line",
                "python3 - <<'A'; cat > notes.md <<'B'\nprint(1)\nA\nFix: open('src/a.ts','w') was wrong\nB",
            ),
            (
                "second heredoc text naming a code write",
                "cat > a.md <<'A' && cat > b.md <<'B'\nx\nA\necho y > src/a.ts\nB",
            ),
        ):
            with self.subTest(label):
                self.assertEqual(after_shell(command), "pass")


class SelfReview(unittest.TestCase):
    """A review, a test pass or a push after a code edit waits for the walk of the workspace's self-review checklist."""

    def setUp(self):
        self.root = tempfile.mkdtemp(dir=STATE)
        self.checklist = pathlib.Path(self.root, ".workspace", "self-review", "checklist.md")
        self.checklist.parent.mkdir(parents=True)
        self.checklist.write_text("# checklist\n")

    def call(self, tool_input, rows, tool="Agent", session=None):
        path = pathlib.Path(STATE, uuid.uuid4().hex + ".jsonl")
        path.write_text("\n".join(rows) + "\n")
        payload = {
            "session_id": session or uuid.uuid4().hex,
            "hook_event_name": "PreToolUse",
            "tool_name": tool,
            "tool_input": tool_input,
            "cwd": self.root,
            "transcript_path": str(path),
        }
        env = {**os.environ, "TMPDIR": STATE, "CLAUDE_PROJECT_DIR": self.root}
        p = subprocess.run([sys.executable, HOOK], input=json.dumps(payload), capture_output=True, text=True, env=env)
        return p.returncode, p.stderr

    EDIT = use("Edit", file_path="/w/src/a.ts", old_string="a", new_string="b")
    WALK = use("Read", file_path="/w/.workspace/self-review/checklist.md")
    CALLERS = use("Bash", command='cd /w && uv run "$HOME"/workspace/agents/scripts/diff-callers.py')
    REVIEWER = {"subagent_type": "reviewer", "prompt": "review the diff"}

    def test_a_review_after_a_code_edit_with_no_walk_is_refused_once(self):
        for kind in ("reviewer", "tester"):
            with self.subTest(kind):
                sid = uuid.uuid4().hex
                code, err = self.call({"subagent_type": kind, "prompt": "x"}, [USER, self.EDIT], session=sid)
                self.assertEqual(code, 2)
                self.assertIn("self-review/checklist.md", err)
                seen = [USER, self.EDIT, refused("Agent", err)]
                self.assertEqual(self.call({"subagent_type": kind, "prompt": "x"}, seen, session=sid)[0], 0)

    def test_each_kind_of_review_is_refused_on_its_own(self):
        sid = uuid.uuid4().hex
        for tool, tool_input in (
            ("Agent", self.REVIEWER),
            ("Agent", {"subagent_type": "tester", "prompt": "x"}),
            ("Bash", {"command": "git push -u origin b"}),
        ):
            with self.subTest(tool_input):
                code, err = self.call(tool_input, [USER, self.EDIT], tool=tool, session=sid)
                self.assertEqual(code, 2)
                self.assertIn("self-review/checklist.md", err)

    def test_a_transcript_the_check_cannot_read_keeps_the_push_refusal(self):
        broken = row("assistant", content=[{"type": "tool_use", "name": "Edit", "input": "oops"}])
        code, err = self.call({"command": "git push -u origin b"}, [USER, broken, self.EDIT], tool="Bash")
        self.assertEqual(code, 2)
        self.assertIn("nothing in this call ran", err.lower())

    def test_a_push_or_pull_request_after_a_code_edit_with_no_walk_is_refused(self):
        for command in ("git push -u origin b", "gh pr create --title t"):
            with self.subTest(command):
                code, err = self.call({"command": command}, [USER, self.EDIT], tool="Bash")
                self.assertEqual(code, 2)
                self.assertIn("self-review/checklist.md", err)

    def test_a_walk_and_a_caller_search_after_the_last_code_edit_let_the_review_through(self):
        for label, walk in (
            ("read", self.WALK),
            ("shell read", use("Bash", command="cat .workspace/self-review/checklist.md")),
            ("read after a cd", use("Bash", command="cd /w && sed -n 1,40p .workspace/self-review/checklist.md")),
        ):
            with self.subTest(label):
                self.assertEqual(self.call(self.REVIEWER, [USER, self.EDIT, walk, self.CALLERS])[0], 0)

    def test_a_shell_command_that_only_names_the_checklist_is_not_a_walk(self):
        for cmd in (
            "git diff HEAD -- .workspace/self-review/checklist.md",
            "git add .workspace/self-review/checklist.md",
            "git log -1 --oneline -- .workspace/self-review/checklist.md",
            "git diff HEAD -- .workspace/self-review/checklist.md | head -40",
            "git log -p -- .workspace/self-review/checklist.md | less",
            "git add .workspace/self-review/checklist.md && cat README.md",
            "cat > .workspace/self-review/checklist.md <<'EOF'\nx\nEOF",
            "sed -i '' s/a/b/ .workspace/self-review/checklist.md",
            "sed -ie s/a/b/ .workspace/self-review/checklist.md",
            "sed -Ei '' s/a/b/ .workspace/self-review/checklist.md",
        ):
            with self.subTest(cmd):
                code, err = self.call(self.REVIEWER, [USER, self.EDIT, use("Bash", command=cmd), self.CALLERS])
                self.assertEqual(code, 2)
                self.assertIn("the walk of", err)

    def test_a_walk_with_no_caller_search_is_refused_and_names_the_search(self):
        code, err = self.call(self.REVIEWER, [USER, self.EDIT, self.WALK])
        self.assertEqual(code, 2)
        self.assertIn("diff-callers.py", err)
        self.assertNotIn("the walk of", err)

    def test_a_port_from_shell_needs_an_old_against_new_run(self):
        read_old = use("Read", file_path="/w/bin/guard-git.sh")
        write_new = use("Write", file_path="/w/bin/guard-git.py", content="x")
        port = [USER, read_old, write_new, self.WALK, self.CALLERS]
        code, err = self.call(self.REVIEWER, port)
        self.assertEqual(code, 2)
        self.assertIn("port-diff.py", err)
        ran = use("Bash", command='uv run "$HOME"/workspace/agents/scripts/port-diff.py --old a --new b --cases c')
        self.assertEqual(self.call(self.REVIEWER, [*port, ran])[0], 0)

    def test_a_mention_of_the_caller_search_is_not_a_run(self):
        for cmd in ("git add scripts/diff-callers.py", "cat scripts/diff-callers.py"):
            with self.subTest(cmd):
                code, err = self.call(self.REVIEWER, [USER, self.EDIT, self.WALK, use("Bash", command=cmd)])
                self.assertEqual(code, 2)

    def test_a_port_read_in_any_order_or_by_shell_needs_an_old_against_new_run(self):
        for label, calls in (
            (
                "written first",
                [use("Write", file_path="/w/bin/x.py", content="x"), use("Read", file_path="/w/bin/x.sh")],
            ),
            (
                "read by cat",
                [use("Bash", command="cat /w/bin/x.sh"), use("Write", file_path="/w/bin/x.py", content="x")],
            ),
            (
                "hyphen to underscore",
                [use("Read", file_path="/w/bin/x-y.sh"), use("Write", file_path="/w/bin/x_y.py", content="x")],
            ),
        ):
            with self.subTest(label):
                code, err = self.call(self.REVIEWER, [USER, *calls, self.WALK, self.CALLERS])
                self.assertEqual(code, 2)
                self.assertIn("port-diff.py", err)

    def test_a_python_file_with_no_shell_original_needs_no_port_run(self):
        read_other = use("Read", file_path="/w/bin/other.sh")
        write_new = use("Write", file_path="/w/bin/guard-git.py", content="x")
        self.assertEqual(self.call(self.REVIEWER, [USER, read_other, write_new, self.WALK, self.CALLERS])[0], 0)

    def test_a_code_edit_after_the_walk_needs_a_new_walk(self):
        self.assertEqual(self.call(self.REVIEWER, [USER, self.WALK, self.CALLERS, self.EDIT])[0], 2)
        shell_edit = use("Bash", command="sed -i '' 's/a/b/' /w/src/a.ts")
        self.assertEqual(self.call(self.REVIEWER, [USER, self.WALK, self.CALLERS, shell_edit])[0], 2)

    def test_no_code_edit_or_no_checklist_or_another_agent_passes(self):
        doc_edit = use("Edit", file_path="/w/docs/a.md", old_string="a", new_string="b")
        self.assertEqual(self.call(self.REVIEWER, [USER, doc_edit])[0], 0)
        self.assertEqual(self.call({"subagent_type": "researcher", "prompt": "x"}, [USER, self.EDIT])[0], 0)
        self.checklist.unlink()
        self.assertEqual(self.call(self.REVIEWER, [USER, self.EDIT])[0], 0)


class SettledAsk(unittest.TestCase):
    SETTLED = (
        "Should I open the PR now? The gh pr create prompt is where you approve it.",
        "Should I close DPT-12404 now and open a follow-up ticket for those two ports?",
        "May I create a tracker ticket for this change under the epic DPT-10085 and pick it?",
        "Should I file a follow-up tracker ticket for the two ports?",
        "Should DPT-12429 stay open in the backlog, or be closed as Won't Do?",
        "Do you want a small script that counts log rows per class?",
        "Should I go ahead and open the PR?",
        "Want me to open the PR?",
        "Close DPT-12429 or leave it open?",
        "Should DPT-12688 stay open?",
    )
    OPEN = (
        "Which product id is AXA EVT premium dunning?",
        "Should workflow classify policy not found as permanent? That sends events to review after 1 attempt.",
        "Shall I start? You asked for the plan only.",
        "Open the PR now",
        "Do you want me to push feat/DPT-1-x to alteos/services-monorepo?",
        "Do you want me to post the comment on DPT-123?",
        "Do you want a retry cap of 3 or 5? 3 sends more events to review.",
        "Should the invoice fix go in its own PR or in #4263?",
        "Close DPT-12688, or move it to Open with a comment naming what merged?",
    )

    def reply(self, ask):
        return say(f"**Size:** S\n\nThe fix is written.\n\n1. {ask}")

    def test_a_settled_ask_is_sent_back_once(self):
        for ask in self.SETTLED:
            with self.subTest(ask=ask):
                sid = uuid.uuid4().hex
                self.assertEqual(stop([USER, self.reply(ask)], sid), "block")
                self.assertEqual(stop([USER, self.reply(ask)], sid, stop_hook_active=True), "pass")
                self.assertEqual(stop([USER, self.reply(ask)], sid), "pass")

    def test_an_open_ask_or_unnumbered_line_passes(self):
        for ask in self.OPEN:
            with self.subTest(ask=ask):
                self.assertEqual(stop([USER, self.reply(ask)]), "pass")
        self.assertEqual(stop([USER, say("Do you want a script for it?")]), "pass")

    def test_a_settled_ask_keeps_the_done_check(self):
        text = "**Size S**\n\nThe parser is fixed.\n\n1. Should I open the PR now?"
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", dir=STATE, delete=False) as f:
            f.write("\n".join([USER, Stop.EDIT, say(text)]) + "\n")
        out = run({"session_id": uuid.uuid4().hex, "hook_event_name": "Stop", "transcript_path": f.name})[1]
        self.assertIn("Inside the ask", out)
        self.assertIn("A code change", out)


if __name__ == "__main__":
    unittest.main()
