#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Critical-path cases for board.py and the board page it builds. Run: uv run skills/board/scripts/test_board.py
BOARD_PY names another copy of the subject, which the mutant run uses."""

import datetime
import json
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
SUBJECT = os.environ.get("BOARD_PY") or os.path.join(HERE, "board.py")
DROP = ("CLAUDE_CODE_SESSION_ID", "BOARD")
MB = 1 << 20


def ago(days):
    return (datetime.datetime.now() - datetime.timedelta(days=days)).strftime("%Y-%m-%d %H:%M")


def text(path, seed, size=2 * MB):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write((f"a line of a captured log {seed}\n" * (size // 20))[:size])


class Case(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.t, True)
        self.ws = os.path.join(self.t, "ws")
        self.r = os.path.join(self.ws, ".workspace", "board")
        self.a = os.path.join(self.r, "artifacts")
        os.makedirs(self.r)

    def b(self, *args, cwd=None, root=None, env=None, timeout=90):
        e = {k: v for k, v in os.environ.items() if k not in DROP}
        e |= env or {}
        return subprocess.run(
            [sys.executable, SUBJECT, "--root", root or self.r, *args],
            capture_output=True,
            text=True,
            cwd=cwd,
            env=e,
            timeout=timeout,
        )

    def ok(self, *args, **kw):
        p = self.b(*args, **kw)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p

    def no(self, *args, **kw):
        p = self.b(*args, **kw)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        return p

    def q(self, sql, root=None):
        with sqlite3.connect(os.path.join(root or self.r, "board.db")) as c:
            if sql.count(";"):
                c.executescript(sql)
                return []
            return c.execute(sql).fetchall()

    def add(self, topic, block, iid, *extra):
        return self.ok("add", topic, block, iid, "--title", iid, *extra)

    def d(self, topic, block, iid):
        return os.path.join(self.a, topic, block, *iid.split("/"))

    def proof(self, topic, block, iid, name="run.md"):
        path = os.path.join(self.d(topic, block, iid), "evidence", name)
        self.touch(path, "proof\n")

    def snap(self, iid):
        return self.q(f"select * from item where id = '{iid}'"), self.q(f"select * from log where item = '{iid}'")

    def get(self, iid, col):
        return self.q(f"select {col} from item where id = '{iid}'")[0][0]

    def status(self, iid):
        return self.get(iid, "status || '/' || reason")

    def touch(self, path, content="x\n"):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(content)


class DoneNeedsProof(Case):
    def setUp(self):
        super().setUp()
        self.add("t", "b", "1.1")

    def test_done_with_no_evidence_is_refused_and_the_item_is_left_alone(self):
        before = self.snap("1.1")
        self.no("mv", "1.1", "done")
        self.assertEqual(self.snap("1.1"), before)

    def test_done_with_only_an_empty_folder_and_a_dot_file_in_evidence_is_refused(self):
        os.makedirs(os.path.join(self.d("t", "b", "1.1"), "evidence", "sub"))
        self.touch(os.path.join(self.d("t", "b", "1.1"), "evidence", ".DS_Store"))
        self.no("mv", "1.1", "done")

    def test_done_with_a_file_in_evidence_is_accepted(self):
        self.proof("t", "b", "1.1")
        self.ok("mv", "1.1", "done")
        self.assertEqual(self.status("1.1"), "done/")

    def test_done_with_a_file_in_a_folder_under_evidence_is_accepted(self):
        self.proof("t", "b", "1.1", "sub/run.log")
        self.ok("mv", "1.1", "done")

    def test_done_with_a_reason_needs_no_evidence(self):
        self.ok("mv", "1.1", "done", "--reason", "wont do")
        self.assertEqual(self.status("1.1"), "done/wont do")

    def test_done_with_an_evidence_path_that_exists_is_accepted(self):
        self.touch(os.path.join(self.a, "t", "b", "proof.md"))
        self.ok("mv", "1.1", "done", "--evidence", "../proof.md")
        self.assertEqual(self.status("1.1"), "done/")

    def test_done_with_an_evidence_path_that_is_missing_is_refused_and_leaves_the_item_alone(self):
        before = self.snap("1.1")
        self.no("mv", "1.1", "done", "--evidence", "../missing.md")
        self.assertEqual(self.snap("1.1"), before)

    def test_done_with_a_parked_prompt_as_its_evidence_is_refused(self):
        card = os.path.join(self.ws, "t.prompt.md")
        self.touch(card)
        self.no("mv", "1.1", "done", "--evidence", os.path.relpath(card, self.d("t", "b", "1.1")))

    def test_done_with_the_item_s_own_folder_as_its_evidence_is_refused(self):
        self.proof("t", "b", "1.1")
        self.add("t", "b", "1.2", "--evidence", ".")
        self.touch(os.path.join(self.d("t", "b", "1.2"), "notes.md"))
        self.no("mv", "1.2", "done")

    def test_done_with_an_evidence_path_naming_an_empty_folder_is_refused(self):
        os.makedirs(os.path.join(self.a, "t", "b", "empty"))
        self.add("t", "b", "1.2", "--evidence", "../empty")
        self.no("mv", "1.2", "done")

    def test_add_straight_to_done_with_no_evidence_is_refused_and_leaves_no_row(self):
        self.no("add", "t", "b", "E-5", "--title", "e", "--status", "done")
        self.assertEqual(self.q("select count(*) from item where id = 'E-5'"), [(0,)])

    def test_a_cwd_relative_evidence_path_is_accepted(self):
        self.touch(os.path.join(self.ws, "docs", "plan.md"))
        self.add("t", "b", "1.2")
        self.ok("mv", "1.2", "done", "--evidence", "docs/plan.md", cwd=self.ws)

    def test_a_cwd_path_outside_the_workspace_is_stored_as_given(self):
        outside = os.path.join(self.t, "c2")
        self.touch(os.path.join(outside, "evidence", "run.md"))
        self.ok("add", "t", "e", "E-20", "--title", "e", "--evidence", "evidence/run.md", cwd=outside)
        self.assertEqual(self.get("E-20", "evidence"), "evidence/run.md")

    def test_a_cwd_relative_evidence_path_never_binds_to_a_same_named_decoy(self):
        ws, board = os.path.join(self.t, "w4"), os.path.join(self.t, "w4", ".workspace", "board")
        os.makedirs(os.path.join(ws, ".workspace"))
        os.makedirs(os.path.join(self.t, "d4", "board"))
        os.symlink(os.path.join(self.t, "d4", "board"), board)
        self.touch(os.path.join(ws, "docs", "plan.md"), "t")
        self.touch(os.path.join(ws, "w4", "docs", "plan.md"), "decoy")
        self.ok("add", "t", "e", "X-1", "--title", "x", root=board)
        self.ok("mv", "X-1", "done", "--evidence", "docs/plan.md", cwd=ws, root=board)
        stored = self.q("select evidence from item where id = 'X-1'", board)[0][0]
        item = os.path.join(board, "artifacts", "t", "e", "X-1")
        target = os.path.normpath(os.path.join(item, stored))
        self.assertEqual(Path(target).read_text() if os.path.isfile(target) else "unresolved", "t")

    def test_a_path_through_a_symlink_and_dot_dot_is_never_bound_to_a_decoy(self):
        ws, board = os.path.join(self.t, "w5"), os.path.join(self.t, "w5", ".workspace", "board")
        os.makedirs(os.path.join(ws, ".workspace"))
        os.makedirs(os.path.join(self.t, "d5", "board"))
        os.makedirs(os.path.join(ws, "a", "b"))
        os.symlink(os.path.join(self.t, "d5", "board"), board)
        os.symlink(os.path.join(ws, "a", "b"), os.path.join(ws, "lnk"))
        self.touch(os.path.join(ws, "a", "docs", "plan.md"), "real")
        self.touch(os.path.join(ws, "docs", "plan.md"), "decoy")
        self.ok("add", "t", "e", "Y-1", "--title", "y", root=board)
        p = self.b("mv", "Y-1", "done", "--evidence", "lnk/../docs/plan.md", cwd=ws, root=board)
        self.assertIn(p.returncode, (0, 1))
        self.assertNotIn("Traceback", p.stderr)
        stored = self.q("select evidence from item where id = 'Y-1'", board)[0][0]
        target = os.path.normpath(os.path.join(board, "artifacts", "t", "e", "Y-1", stored))
        self.assertNotEqual(Path(target).read_text() if os.path.isfile(target) else "", "decoy")


class Statuses(Case):
    def setUp(self):
        super().setUp()
        self.add("t", "b", "1.1")

    def test_a_status_outside_the_list_is_refused_and_leaves_the_item_alone(self):
        before = self.snap("1.1")
        self.no("mv", "1.1", "dropped")
        self.assertEqual(self.snap("1.1"), before)

    def test_a_reason_of_another_status_is_refused_and_leaves_the_item_alone(self):
        before = self.snap("1.1")
        self.no("mv", "1.1", "on-hold", "--reason", "testing")
        self.no("mv", "1.1", "done", "--reason", "nonsense")
        self.assertEqual(self.snap("1.1"), before)

    def test_dropping_a_pull_request_the_item_lacks_is_refused(self):
        self.ok("mv", "1.1", "in-progress", "--pr", "https://g/p/2")
        self.no("mv", "1.1", "in-progress", "--drop-pr", "https://g/p/9")
        self.assertEqual(self.get("1.1", "pr"), "https://g/p/2")

    def test_dropping_one_pull_request_keeps_the_rest(self):
        self.ok("mv", "1.1", "in-progress", "--pr", "https://g/p/1")
        self.ok("mv", "1.1", "in-progress", "--pr", "https://g/p/2")
        self.ok("mv", "1.1", "in-progress", "--drop-pr", "https://g/p/1")
        self.assertEqual(self.get("1.1", "pr"), "https://g/p/2")

    def test_a_move_with_no_owner_keeps_the_owner(self):
        self.ok("mv", "1.1", "in-review", "--owner", "x")
        self.ok("mv", "1.1", "in-review", "--reason", "testing")
        self.assertEqual(self.get("1.1", "owner"), "x")

    def test_land_records_the_commit_in_review_testing_and_keeps_the_owner(self):
        self.ok("mv", "1.1", "in-progress", "--owner", "x")
        self.ok("land", "abc123", "1.1", env={"CLAUDE_CODE_SESSION_ID": "s-2"})
        self.assertEqual(
            (self.get("1.1", "landed"), self.status("1.1"), self.get("1.1", "owner")),
            ("abc123", "in review/testing", "x"),
        )

    def test_log_keeps_the_status_and_its_since(self):
        self.ok("mv", "1.1", "in-progress")
        since = self.get("1.1", "since")
        self.ok("log", "1.1", "review posted")
        self.assertEqual((self.status("1.1"), self.get("1.1", "since")), ("in progress/", since))
        self.no("log", "NOPE-1", "x")


class Ids(Case):
    def setUp(self):
        super().setUp()
        self.add("t", "b", "1.1")

    def test_an_id_taken_in_another_block_or_topic_is_refused(self):
        self.no("add", "t", "other", "1.1", "--title", "dup")
        self.no("add", "t2", "b", "1.1", "--title", "dup")
        self.no("add", "t", "b2", "1.1", "--title", "dup")
        self.assertEqual(self.q("select count(*) from item where id = '1.1'"), [(1,)])

    def test_a_reserved_name_is_refused_as_a_topic_block_or_id(self):
        self.no("add", "t", "artifacts", "--title", "x")
        self.no("add", "t", "b", "evidence", "--title", "x")
        self.no("add", "_status", "x", "--title", "x")

    def test_a_block_cannot_be_added_inside_a_ticket_and_a_ticket_cannot_cover_a_block(self):
        self.ok("add", "t", "ABC-9", "--title", "x")
        self.no("add", "t", "ABC-9", "X", "--title", "x")
        self.no("add", "t", "b", "--title", "x")

    def test_a_scope_that_holds_no_such_item_is_refused(self):
        self.no("show", "b2/1.1")
        self.no("mv", "b2/1.1", "in-progress")

    def test_an_id_holding_a_slash_resolves_whole(self):
        self.add("t", "b", "fix/DPT-1-x")
        self.ok("mv", "fix/DPT-1-x", "in-progress")
        self.assertEqual(self.status("fix/DPT-1-x"), "in progress/")
        self.assertEqual(self.status("1.1"), "todo/")


class Rename(Case):
    def test_rename_moves_the_folder_repoints_fixes_and_keeps_the_log(self):
        self.add("t", "c", "old", "--status", "in-progress", "--owner", "dev")
        self.add("t", "c", "D-9", "--kind", "defect", "--fixes", "old")
        self.proof("t", "c", "old")
        self.ok("rename", "old", "DPT-1", "--jira", "DPT-1")
        self.assertEqual(
            self.q("select id, status, owner, jira from item where id = 'DPT-1'"),
            [("DPT-1", "in progress", "dev", "DPT-1")],
        )
        self.assertEqual(self.get("D-9", "fixes"), "DPT-1")
        self.assertEqual(self.q("select count(*) from log where item = 'DPT-1'"), [(3,)])
        self.assertTrue(os.path.isfile(os.path.join(self.d("t", "c", "DPT-1"), "evidence", "run.md")))
        self.assertFalse(os.path.exists(self.d("t", "c", "old")))
        self.no("show", "old")

    def test_rename_keeps_the_proof_other_items_find_in_the_moved_folder(self):
        self.add("t", "c", "old")
        self.proof("t", "c", "old")
        self.add("t", "c", "D-9", "--status", "done", "--evidence", "../old/evidence/run.md")
        self.add("t", "c", "D-8", "--status", "done", "--evidence", "../old/evidence/run.md#case-2")
        self.ok("rename", "old", "DPT-1")
        self.assertEqual(self.get("D-9", "evidence"), "../DPT-1/evidence/run.md")
        self.assertEqual(self.get("D-8", "evidence"), "../DPT-1/evidence/run.md#case-2")
        self.ok("check")

    def test_rename_onto_a_taken_or_reserved_id_is_refused_and_leaves_the_item_alone(self):
        self.add("t", "c", "a")
        self.add("t", "c", "taken")
        self.proof("t", "c", "a")
        before = self.snap("a")
        self.no("rename", "a", "taken")
        self.no("rename", "a", "evidence")
        self.assertEqual(self.snap("a"), before)
        self.assertTrue(os.path.isdir(self.d("t", "c", "a")))

    def test_rename_to_the_same_id_with_jira_sets_only_the_ticket(self):
        self.add("t", "c", "D-9", "--kind", "defect", "--fixes", "X")
        self.ok("rename", "D-9", "D-9", "--jira", "DPT-7")
        self.assertEqual(self.q("select jira, fixes from item where id = 'D-9'"), [("DPT-7", "X")])


class Check(Case):
    def setUp(self):
        super().setUp()
        self.add("t", "b", "1.1")
        self.proof("t", "b", "1.1")

    def faulty(self, needle):
        p = self.no("check")
        self.assertIn(needle, p.stdout)

    def test_a_done_item_with_no_evidence_fails_check_and_ls_ends_with_the_fault_count(self):
        self.q("update item set status = 'done', reason = '' where id = '1.1'")
        shutil.rmtree(os.path.join(self.d("t", "b", "1.1"), "evidence"))
        self.faulty("t/b/1.1: done with no reason")
        self.assertEqual(self.ok("ls").stdout.splitlines()[-1], "(check fails: 1; board.py check lists them)")

    def test_a_board_with_proof_passes_check_and_ls_shows_no_fault_count(self):
        self.ok("mv", "1.1", "done")
        self.ok("check")
        self.assertNotIn("check fails", self.ok("ls", "--all").stdout)

    def test_a_reason_outside_its_status_list_fails_check(self):
        self.q("update item set reason = 'testing' where id = '1.1'")
        self.faulty("t/b/1.1: reason")

    def test_an_evidence_path_to_a_parked_prompt_fails_check_with_or_without_an_anchor(self):
        self.add("t", "b", "P-1", "--evidence", "../../../../t.prompt.md")
        self.faulty("t/b/P-1: evidence: points at a parked prompt")
        self.q("update item set evidence = '../../../../t.prompt.md#x' where id = 'P-1'")
        self.faulty("t/b/P-1: evidence: points at a parked prompt")

    def test_proof_in_an_artifacts_folder_inside_an_item_fails_check(self):
        self.touch(os.path.join(self.d("t", "b", "1.1"), "artifacts", "evidence", "a.png"))
        self.faulty("t/b/1.1/artifacts: an artifacts/ folder inside artifacts/")

    def test_a_cache_folder_fails_check_naming_it(self):
        self.touch(os.path.join(self.d("t", "b", "1.1"), "gsi", ".terraform", "providers", "p"))
        self.faulty("t/b/1.1/gsi/.terraform: a cache folder")

    def test_a_folder_under_artifacts_with_no_topic_row_warns(self):
        os.makedirs(os.path.join(self.a, "nope"))
        self.assertIn("warn nope: a folder with no topic row", self.ok("check").stdout)

    def test_an_artifacts_folder_right_under_artifacts_fails_check(self):
        os.makedirs(os.path.join(self.a, "artifacts"))
        self.faulty("artifacts: an artifacts/ folder inside artifacts/")

    def test_an_artifacts_folder_inside_a_topic_folder_with_no_topic_row_fails_check(self):
        os.makedirs(os.path.join(self.a, "nope", "artifacts"))
        self.faulty("nope/artifacts: an artifacts/ folder inside artifacts/")

    def test_a_root_folder_other_than_artifacts_fails_check(self):
        os.makedirs(os.path.join(self.r, "nowhere"))
        self.faulty("nowhere: the board root holds only")

    def test_a_fixes_target_off_the_board_warns(self):
        self.add("t", "b", "D-2", "--kind", "defect", "--fixes", "NOPE")
        self.assertIn("warn t/b/D-2: fixes NOPE", self.ok("check").stdout)

    def test_a_file_over_20_mb_warns_and_exactly_20_mb_does_not(self):
        ev = os.path.join(self.d("t", "b", "1.1"), "evidence")
        with open(os.path.join(ev, "at.bin"), "wb") as f:
            f.truncate(20 * MB)
        self.assertNotIn("at.bin", self.ok("check").stdout)
        with open(os.path.join(ev, "over.bin"), "wb") as f:
            f.truncate(20 * MB + 1)
        self.assertIn("warn t/b/1.1/evidence/over.bin: 20 MB, over the 20 MB", self.ok("check").stdout)

    def test_an_item_folder_over_200_mb_warns_and_exactly_200_mb_does_not(self):
        ev = os.path.join(self.d("t", "b", "1.1"), "evidence")
        for n in range(10):
            with open(os.path.join(ev, f"p{n}.bin"), "wb") as f:
                f.truncate(20 * MB - 6 * (n == 9))
        self.assertNotIn("t/b/1.1: ", self.ok("check").stdout)
        with open(os.path.join(ev, "p10.bin"), "wb") as f:
            f.truncate(MB)
        self.assertIn("warn t/b/1.1: 201 MB, over the 200 MB", self.ok("check").stdout)


class Ls(Case):
    def test_stale_lists_open_items_at_the_days_or_more_and_leaves_done_out(self):
        self.add("t", "a", "A-1", "--status", "in-review", "--owner", "o")
        self.add("t", "a", "A-7", "--status", "on-hold", "--reason", "blocked", "--owner", "o")
        self.touch(os.path.join(self.a, "t", "a", "proof.md"))
        self.add("t", "a", "A-3", "--status", "done", "--evidence", "../proof.md")
        self.q(
            f"update item set since = '{ago(3)}' where id = 'A-1'; update item set since = '{ago(5)}' where id = 'A-7'; update item set since = '{ago(9)}' where id = 'A-3'"
        )
        ids = lambda n: [ln.split()[3] for ln in self.ok("ls", "--stale", str(n)).stdout.splitlines()]
        self.assertEqual((sorted(ids(3)), ids(4)), (["A-1", "A-7"], ["A-7"]))

    def test_stale_lists_an_open_item_whose_since_holds_no_date(self):
        self.add("t", "a", "A-6", "--status", "in-review", "--owner", "o")
        self.q("update item set since = '' where id = 'A-6'")
        self.assertIn(" A-6 ", self.ok("ls", "--stale", "4").stdout)


class Unblocked(Case):
    def setUp(self):
        super().setUp()
        for i in ("X-1", "X-1.8", "X-2"):
            self.add("t", "b", i)
        self.add("t", "b", "H-1", "--status", "on-hold", "--reason", "blocked", "--note", "after X-1 lands")
        self.add("t", "b", "H-2", "--status", "on-hold", "--reason", "blocked", "--note", "waits on X-1.8")
        self.add("t", "b", "H-3", "--status", "in-progress", "--note", "needs X-1 first")
        self.add("t", "b", "H-4", "--status", "on-hold", "--reason", "blocked", "--note", "after X-1")
        self.ok("mv", "H-4", "in-progress")
        self.ok("mv", "H-4", "on-hold", "--reason", "waiting", "--note", "the user")
        self.ok("log", "H-1", "still nothing")
        self.proof("t", "b", "X-1")

    def test_done_names_only_the_items_on_hold_whose_current_hold_waits_on_it(self):
        out = self.ok("mv", "X-1", "done").stdout
        self.assertEqual([ln.split()[1] for ln in out.splitlines() if ln.startswith("unblocked:")], ["H-1"])

    def test_done_by_a_ruling_also_names_the_item_that_waits_on_it(self):
        self.add("t", "b", "H-5", "--status", "on-hold", "--reason", "blocked", "--note", "needs X-2")
        self.assertIn("unblocked: H-5", self.ok("mv", "X-2", "done", "--reason", "wont do").stdout)


class Prs(Case):
    U = "https://github.com/o/r/pull"

    def setUp(self):
        super().setUp()
        self.bin = os.path.join(self.t, "bin")
        os.makedirs(self.bin)
        gh = os.path.join(self.bin, "gh")
        with open(gh, "w") as f:
            f.write(f"""#!{sys.executable}
import os, subprocess, sys
n = sys.argv[3].rsplit("/", 1)[1]
ans = {{
    "21": '{{"mergeCommit":{{"oid":"aaa"}},"mergedAt":"2026-10-20T10:00:00Z","state":"MERGED"}}',
    "22": '{{"mergeCommit":{{"oid":"bbb"}},"mergedAt":"2026-10-21T10:00:00Z","state":"MERGED"}}',
    "23": '{{"mergeCommit":null,"mergedAt":null,"state":"CLOSED"}}',
    "24": '{{"mergeCommit":null,"mergedAt":null,"state":"OPEN"}}',
    "26": '{{"mergeCommit":{{"oid":"ccc"}},"mergedAt":"2026-10-19T10:00:00Z","state":"MERGED"}}',
    "27": '{{"mergeCommit":{{"oid":"ddd"}},"mergedAt":"2026-10-22T10:00:00Z","state":"MERGED"}}',
}}
if n == "27":
    subprocess.run([sys.executable, os.environ["SUBJECT"], "--root", os.environ["ROOT"], "mv", "M-7", "in-review", "--owner", "o", "--pr", "{self.U}/24"], capture_output=True)
if n not in ans:
    sys.exit(1)
print(ans[n])
""")
        os.chmod(gh, 0o755)
        self.run_prs()

    def pr(self, iid, *urls, **kw):
        args = ["--status", "in-review", "--owner", "o"]
        self.add("t", "m", iid, *args, "--pr", f"{self.U}/{urls[0]}", *kw.get("extra", []))
        for u in urls[1:]:
            self.ok("mv", iid, "in-review", "--owner", "o", "--pr", f"{self.U}/{u}")

    def run_prs(self):
        self.pr("M-1", 21, 22, 26)
        self.pr("M-2", 23)
        self.pr("M-3", 21, 24)
        self.add(
            "t", "m", "M-4", "--status", "in-review", "--reason", "testing", "--owner", "o", "--pr", f"{self.U}/21"
        )
        self.pr("M-6", 25)
        self.pr("M-7", 27)
        self.pr("M-8", 22)
        self.proof("t", "m", "M-8")
        self.touch(os.path.join(self.d("t", "m", "M-8"), "pr.patch"))
        self.touch(os.path.join(self.r, "ext.md"), "pass\n")
        self.pr("M-9", 22, extra=["--evidence", "../../../../ext.md"])
        self.pr("M-10", 22, extra=["--size", "M", "--evidence", "../../../../ext.md"])
        self.pr("M-11", 22, extra=["--size", "L", "--evidence", "../../../../ext.md"])
        self.ok("mv", "M-11", "in-review", "--owner", "o", "--prover", "tester", "--reviewer", "reviewer")
        env = {"PATH": self.bin + os.pathsep + os.environ["PATH"], "SUBJECT": SUBJECT, "ROOT": self.r}
        p = self.b("prs", env=env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.out = p.stdout

    def test_an_item_whose_pull_requests_all_merged_lands_on_the_commit_merged_last_and_keeps_its_owner(self):
        self.assertEqual(
            (self.status("M-1"), self.get("M-1", "landed"), self.get("M-1", "owner")), ("in review/testing", "bbb", "o")
        )

    def test_a_pull_request_closed_unmerged_leaves_the_item_waiting_and_is_named(self):
        self.assertEqual(self.status("M-2"), "in review/")
        self.assertRegex(self.out, r"M-2.*pull/23")

    def test_an_open_pull_request_leaves_the_item_waiting(self):
        self.assertEqual(self.status("M-3"), "in review/")

    def test_an_item_already_testing_is_untouched(self):
        self.assertEqual(self.get("M-4", "landed"), "")

    def test_an_item_whose_pull_request_cannot_be_read_is_untouched_and_warned_about(self):
        self.assertEqual(self.status("M-6"), "in review/")
        self.assertRegex(self.out, r"warn .*M-6")

    def test_a_merged_item_above_s_lands_and_waits_for_its_done_move_even_when_its_log_names_checks(self):
        for iid in ("M-10", "M-11"):
            self.assertEqual(self.status(iid), "in review/testing")
            self.assertRegex(self.out, rf"{iid}:.*--prover")

    def test_a_pull_request_added_while_prs_reads_gh_keeps_the_item_waiting(self):
        self.assertEqual(self.status("M-7"), "in review/")

    def test_a_merged_item_with_proof_in_evidence_goes_to_done(self):
        self.assertEqual(
            (self.status("M-8"), self.get("M-8", "landed"), self.get("M-8", "owner")), ("done/", "bbb", "o")
        )

    def test_a_merged_item_loses_its_patch_on_done_since_git_holds_it(self):
        self.assertFalse(os.path.exists(os.path.join(self.d("t", "m", "M-8"), "pr.patch")))

    def test_a_merged_item_whose_proof_is_an_evidence_path_goes_to_done(self):
        self.assertEqual(self.status("M-9"), "done/")


class Concurrency(Case):
    def test_moves_from_parallel_processes_keep_every_log_row_and_raise_no_error(self):
        for n in (1, 2, 3):
            self.add("t", "b", str(n))
        code = (
            "import subprocess, sys\n"
            "n, subject, root = sys.argv[1:4]\n"
            "bad = 0\n"
            "for i in range(15):\n"
            "    p = subprocess.run([sys.executable, subject, '--root', root, 'mv', n, 'in-progress', '--owner', 'w', '--note', f'w{n}-{i}'], capture_output=True, text=True)\n"
            "    bad += bool(p.stderr)\n"
            "sys.exit(bad)\n"
        )
        procs = [subprocess.Popen([sys.executable, "-c", code, str(n), SUBJECT, self.r]) for n in (1, 2, 3)]
        self.assertEqual([p.wait() for p in procs], [0, 0, 0])
        self.assertEqual(self.q("select count(*) from log where note like 'w%'"), [(45,)])


class Rm(Case):
    def test_rm_deletes_only_that_topic_s_rows_and_leaves_its_folder(self):
        self.add("t", "b", "R-1")
        self.add("u", "b", "U-1")
        self.proof("t", "b", "R-1")
        self.ok("rm", "t")
        self.assertEqual(self.q("select count(*) from item where topic = 't'"), [(0,)])
        self.assertEqual(self.q("select count(*) from topic where id = 't'"), [(0,)])
        self.assertEqual(self.q("select count(*) from log where topic = 't'"), [(0,)])
        self.assertEqual(self.q("select count(*) from item where topic = 'u'"), [(1,)])
        self.assertTrue(os.path.isfile(os.path.join(self.d("t", "b", "R-1"), "evidence", "run.md")))

    def test_rm_on_an_unknown_topic_is_refused_and_deletes_nothing(self):
        self.add("t", "b", "R-1")
        self.no("rm", "nope")
        self.assertEqual(self.q("select count(*) from item"), [(1,)])


class DoneAboveSNeedsIndependentChecks(Case):
    def setUp(self):
        super().setUp()
        self.add("t", "b", "M-1", "--size", "M")
        self.proof("t", "b", "M-1")

    def test_done_of_an_m_item_with_no_prover_or_reviewer_is_refused_and_moves_nothing(self):
        before = self.snap("M-1")
        for extra in ([], ["--prover", "tester"], ["--reviewer", "reviewer"]):
            p = self.no("mv", "M-1", "done", *extra)
            self.assertIn("--prover", p.stderr)
        self.assertEqual(self.snap("M-1"), before)

    def test_done_of_an_m_item_naming_both_is_accepted_and_the_log_names_them(self):
        self.ok("mv", "M-1", "done", "--note", "run green", "--prover", "fresh tester", "--reviewer", "fresh reviewer")
        self.assertEqual(self.status("M-1"), "done/")
        note = self.q("select note from log where item = 'M-1' and status = 'done'")[0][0]
        self.assertIn("fresh tester", note)
        self.assertIn("fresh reviewer", note)
        self.assertIn("run green", note)

    def test_an_item_sized_l_by_the_move_itself_is_held_to_it(self):
        self.add("t", "b", "S-1")
        self.proof("t", "b", "S-1")
        self.no("mv", "S-1", "done", "--size", "L")

    def test_a_smaller_size_on_the_done_move_does_not_lift_the_check(self):
        self.no("mv", "M-1", "done", "--size", "S")
        self.assertEqual(self.status("M-1"), "todo/")

    def test_one_agent_named_twice_or_a_blank_name_is_refused(self):
        self.no("mv", "M-1", "done", "--prover", "agent a", "--reviewer", "agent a")
        self.no("mv", "M-1", "done", "--prover", " ", "--reviewer", " ")
        self.no("mv", "M-1", "done", "--prover", "Tester", "--reviewer", "tester")
        self.assertEqual(self.status("M-1"), "todo/")

    def test_an_item_added_straight_at_done_is_held_to_the_same_check(self):
        self.touch(os.path.join(self.r, "ext.md"), "pass\n")
        ev = ["--status", "done", "--evidence", "../../../../ext.md", "--size", "L"]
        self.no("add", "t", "b", "L-1", "--title", "x", *ev)
        self.assertEqual(self.q("select count(*) from item where id = 'L-1'"), [(0,)])
        self.ok("add", "t", "b", "L-1", "--title", "x", *ev, "--prover", "tester", "--reviewer", "reviewer")
        self.assertEqual(self.status("L-1"), "done/")

    def test_an_s_item_and_a_done_by_ruling_need_neither(self):
        self.add("t", "b", "S-1", "--size", "S")
        self.proof("t", "b", "S-1")
        self.ok("mv", "S-1", "done")
        self.ok("mv", "M-1", "done", "--reason", "wont do")


class MvSize(Case):
    def test_mv_size_sets_the_size_and_logs_the_move(self):
        self.add("t", "b", "R-1")
        self.ok("mv", "R-1", "in-progress", "--size", "M")
        self.assertEqual(self.q("select size, status from item where id = 'R-1'"), [("M", "in progress")])
        self.ok("mv", "R-1", "in-review")
        self.assertEqual(self.q("select size from item where id = 'R-1'"), [("M",)])

    def test_mv_size_refuses_a_size_outside_s_m_l_and_moves_nothing(self):
        self.add("t", "b", "R-1")
        self.b("mv", "R-1", "in-progress", "--size", "XL")
        self.assertEqual(self.q("select size, status from item where id = 'R-1'"), [("", "todo")])

    def test_add_size_refuses_a_size_outside_s_m_l(self):
        self.add("t", "b", "R-0")
        self.b("add", "t", "b", "R-1", "--title", "x", "--size", "m")
        self.assertEqual(self.q("select count(*) from item where id = 'R-1'"), [(0,)])


class Topic(Case):
    def test_topic_jira_sets_the_key_and_leaves_the_rest(self):
        self.add("t", "b", "R-1")
        self.q("update topic set docs = 'docs/t', jira = 'DPT-1' where id = 't'")
        self.ok("topic", "t", "--jira", "DPT-2")
        self.assertEqual(self.q("select title, docs, jira from topic where id = 't'"), [("t", "docs/t", "DPT-2")])
        self.assertIn("jira: DPT-2", self.ok("topic", "t").stdout)

    def test_topic_jira_on_an_unknown_topic_is_refused_and_adds_no_row(self):
        self.add("t", "b", "R-1")
        self.no("topic", "nope", "--jira", "DPT-2")
        self.assertEqual(self.q("select count(*) from topic where id = 'nope'"), [(0,)])

    def test_topic_rename_moves_rows_plan_ids_fixes_and_folder(self):
        self.add("t", "b", "t.b.1", "--status", "in-progress", "--owner", "dev")
        self.add("t", "b", "D-1", "--kind", "defect", "--fixes", "t.b.1")
        self.add("o", "b", "o.b.1")
        self.proof("t", "b", "t.b.1")
        self.ok("topic", "t", "--rename", "n")
        self.assertEqual(self.q("select id, title from topic where id in ('t', 'n')"), [("n", "n")])
        self.assertEqual(self.q("select topic from block where id = 'b' order by topic"), [("n",), ("o",)])
        self.assertEqual(
            self.q("select id, status, owner from item where topic = 'n' order by id"),
            [("D-1", "todo", ""), ("n.b.1", "in progress", "dev")],
        )
        self.assertEqual(self.get("D-1", "fixes"), "n.b.1")
        self.assertEqual(self.q("select count(*) from log where topic = 't' or item = 't.b.1'"), [(0,)])
        self.assertIn("topic renamed from t", self.ok("show", "n.b.1").stdout)
        self.assertTrue(os.path.isfile(os.path.join(self.d("n", "b", "n.b.1"), "evidence", "run.md")))
        self.assertFalse(os.path.exists(os.path.join(self.a, "t")))
        self.assertEqual(self.q("select topic from item where id = 'o.b.1'"), [("o",)])

    def test_topic_rename_keeps_proof_that_an_evidence_path_finds_in_a_renamed_folder(self):
        self.add("t", "b", "t.b.1")
        self.proof("t", "b", "t.b.1")
        self.add("t", "b", "t.b.2", "--status", "done", "--evidence", "../t.b.1/evidence")
        self.add("o", "b", "o.b.1", "--status", "done", "--evidence", "../../../t/b/t.b.1/evidence/run.md")
        self.ok("topic", "t", "--rename", "n")
        self.assertEqual(self.get("n.b.2", "evidence"), "../n.b.1/evidence")
        self.assertEqual(self.get("o.b.1", "evidence"), "../../../n/b/n.b.1/evidence/run.md")
        self.ok("check")

    def test_topic_rename_onto_a_taken_or_reserved_name_is_refused_and_changes_nothing(self):
        self.add("t", "b", "R-1")
        self.add("o", "b", "R-2")
        before = self.q("select * from item order by id")
        self.no("topic", "t", "--rename", "o")
        self.no("topic", "t", "--rename", "evidence")
        self.assertEqual(self.q("select * from item order by id"), before)


class Compact(Case):
    def done(self, ids, since):
        for i in ids:
            self.q(f"update item set status = 'done', since = '{since}', evidence = '' where id = '{i}'")

    def world(self, *ids):
        for i in ids:
            self.add("z", "c", i)
            os.makedirs(os.path.join(self.d("z", "c", i), "evidence"))

    def log(self, iid, name="run.log", seed=1):
        path = os.path.join(self.d("z", "c", iid), "evidence", name)
        text(path, seed)
        return path

    def test_dry_run_lists_the_file_and_changes_nothing(self):
        self.world("K-old")
        path = self.log("K-old")
        self.done(["K-old"], ago(60))
        out = self.ok("compact", "--dry-run").stdout
        self.assertIn("would try z/c/K-old/evidence/run.log", out)
        self.assertEqual((os.path.isfile(path), os.path.exists(path + ".zst")), (True, False))

    def test_a_text_file_over_1_mb_in_work_done_60_days_ago_is_replaced_by_a_zst_with_its_bytes(self):
        from compression import zstd

        self.world("K-old")
        path = self.log("K-old")
        original = Path(path).read_bytes()
        self.done(["K-old"], ago(60))
        self.ok("compact")
        self.assertFalse(os.path.exists(path))
        self.assertEqual(zstd.decompress(Path(path + ".zst").read_bytes()), original)

    def test_a_file_of_work_done_only_59_days_ago_is_kept(self):
        self.world("K-young")
        path = self.log("K-young")
        self.done(["K-young"], ago(59))
        self.ok("compact")
        self.assertTrue(os.path.isfile(path))

    def test_a_file_of_an_item_still_open_is_kept(self):
        self.world("K-open")
        path = self.log("K-open")
        self.q("update item set status = 'in progress', since = '2026-01-01 00:00' where id = 'K-open'")
        self.ok("compact")
        self.assertTrue(os.path.isfile(path))

    def test_a_file_a_doc_links_is_kept_also_when_the_link_is_percent_encoded(self):
        self.world("K-old")
        a, b = self.log("K-old", "linked.json", 3), self.log("K-old", "my log.txt", 4)
        self.touch(
            os.path.join(self.ws, "docs", "z", "n.md"),
            "[l](../../.workspace/board/artifacts/z/c/K-old/evidence/linked.json)\n[m](../../.workspace/board/artifacts/z/c/K-old/evidence/my%20log.txt)\n",
        )
        self.done(["K-old"], ago(60))
        self.ok("compact")
        self.assertEqual((os.path.isfile(a), os.path.isfile(b)), (True, True))

    def test_a_file_under_an_evidence_path_an_item_names_is_kept(self):
        self.world("K-old")
        path = self.log("K-old", "pinned/p.txt")
        self.done(["K-old"], ago(60))
        self.q("update item set evidence = 'evidence/pinned' where id = 'K-old'")
        self.ok("compact")
        self.assertTrue(os.path.isfile(path))

    def test_a_block_s_shared_file_is_compressed_only_once_every_item_of_the_block_is_done_60_days_ago(self):
        self.world("K-old", "K-open")
        shared = os.path.join(self.a, "z", "c", "evidence", "shared.log")
        text(shared, 8)
        self.done(["K-old"], ago(60))
        self.ok("compact")
        self.assertTrue(os.path.isfile(shared))
        self.ok("mv", "K-open", "done", "--reason", "wont do")
        self.q(f"update item set since = '{ago(60)}' where id = 'K-open'")
        self.ok("compact")
        self.assertTrue(os.path.isfile(shared + ".zst"))

    def test_compact_never_overwrites_an_existing_zst(self):
        self.world("G-1")
        path = self.log("G-1", "pre.log", 9)
        Path(path + ".zst").write_text("old")
        self.done(["G-1"], ago(60))
        self.ok("compact", "--days", "0")
        self.assertEqual((Path(path + ".zst").read_bytes(), os.path.isfile(path)), (b"old", True))

    def test_a_file_whose_zst_tmp_a_crashed_run_left_is_kept_and_the_run_finishes(self):
        self.world("G-1")
        path = self.log("G-1", "left.log", 10)
        Path(path + ".zst.tmp").write_text("partial")
        self.done(["G-1"], ago(60))
        self.ok("compact", "--days", "0")
        self.assertTrue(os.path.isfile(path))

    def test_an_item_whose_done_date_cannot_be_read_is_kept_even_at_days_0(self):
        self.world("G-2")
        path = self.log("G-2")
        self.done(["G-2"], "unknown")
        self.ok("compact", "--days", "0")
        self.assertTrue(os.path.isfile(path))

    def test_compact_runs_past_a_dangling_doc_link(self):
        self.world("K-old")
        self.touch(os.path.join(self.ws, "docs", "z", "n.md"), "x")
        os.symlink("/nonexistent-board-doc.md", os.path.join(self.ws, "docs", "z", "dead.md"))
        self.ok("compact", "--dry-run")


class Prune(Case):
    def p(self, *args):
        return self.ok("prune", *args)

    def item(self, block, iid, since=None, status="done", evidence=""):
        self.add("p", block, iid)
        self.q(
            f"update item set status = '{status}', since = '{since or ago(7)}', evidence = '{evidence}' where id = '{iid}'"
        )

    def shot(self, block, iid, name="shot.png", sub="evidence"):
        self.touch(os.path.join(self.a, "p", block, iid, sub, name), "png")

    def listed(self, *args):
        return {ln.split()[2] for ln in self.p(*args).stdout.splitlines() if ln.startswith("would delete p/")}

    def test_without_yes_a_screenshot_of_work_done_7_days_ago_is_listed_and_nothing_changes(self):
        self.item("a", "P-old")
        self.proof("p", "a", "P-old")
        self.shot("a", "P-old")
        self.assertEqual(self.listed(), {"p/a/P-old/evidence/shot.png"})
        self.assertTrue(os.path.isfile(os.path.join(self.d("p", "a", "P-old"), "evidence", "shot.png")))

    def test_yes_deletes_the_screenshot_and_a_scratch_folder(self):
        self.item("a", "P-old")
        self.proof("p", "a", "P-old")
        self.shot("a", "P-old")
        self.touch(os.path.join(self.d("p", "a", "P-old"), "scratch-1", "sub", "note.md"))
        self.p("--yes")
        self.assertFalse(os.path.exists(os.path.join(self.d("p", "a", "P-old"), "evidence", "shot.png")))
        self.assertFalse(os.path.exists(os.path.join(self.d("p", "a", "P-old"), "scratch-1")))
        self.assertTrue(os.path.isfile(os.path.join(self.d("p", "a", "P-old"), "evidence", "run.md")))

    def test_a_binary_over_20_mb_is_listed_and_one_under_it_is_kept(self):
        self.item("a", "P-old")
        self.proof("p", "a", "P-old")
        for name, mb in (("tool", 21), ("edge", 19)):
            path = os.path.join(self.d("p", "a", "P-old"), "bin", name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(b"\xcf\xfa\xed\xfe" + bytes(mb * MB))
        text(os.path.join(self.d("p", "a", "P-old"), "big.log"), 13, 21 * MB)
        self.assertEqual(self.listed(), {"p/a/P-old/bin/tool"})

    def test_a_file_inside_a_folder_a_doc_links_is_kept(self):
        self.item("a", "P-old")
        self.proof("p", "a", "P-old")
        self.shot("a", "P-old", "x.png", "evidence/linkdir")
        self.touch(
            os.path.join(self.ws, "docs", "p", "n.md"),
            "[b](../../.workspace/board/artifacts/p/a/P-old/evidence/linkdir/)\n",
        )
        self.assertEqual(self.listed(), set())

    def test_work_done_only_6_days_ago_is_kept(self):
        self.item("a", "P-young", ago(6))
        self.proof("p", "a", "P-young")
        self.shot("a", "P-young")
        self.assertEqual(self.listed(), set())

    def test_work_still_open_is_kept(self):
        self.item("a", "P-open", "2026-01-01 00:00", "in progress")
        self.shot("a", "P-open")
        self.assertEqual(self.listed(), set())

    def test_a_screenshot_a_doc_links_is_kept(self):
        self.item("a", "P-old")
        self.proof("p", "a", "P-old")
        self.shot("a", "P-old", "linked.png")
        self.touch(
            os.path.join(self.ws, "docs", "p", "n.md"),
            "[a](../../.workspace/board/artifacts/p/a/P-old/evidence/linked.png)\n",
        )
        self.assertEqual(self.listed(), set())

    def test_a_folder_an_item_names_as_its_evidence_is_kept(self):
        self.item("a", "P-old", evidence="evidence/keep")
        self.proof("p", "a", "P-old")
        self.shot("a", "P-old", "k.png", "evidence/keep")
        self.assertEqual(self.listed(), set())

    def test_the_only_proof_of_a_done_item_is_kept(self):
        self.item("a", "P-only")
        self.shot("a", "P-only", "only.png")
        self.assertEqual(self.listed(), set())

    def test_a_block_whose_own_folder_is_named_scratch_is_kept(self):
        self.item("scratch-b", "S-9")
        self.proof("p", "scratch-b", "S-9")
        self.assertEqual(self.listed(), set())

    def test_a_scratch_folder_that_holds_an_item_folder_is_kept(self):
        self.item("n", "scratch-x/y")
        self.proof("p", "n", "scratch-x/y")
        self.assertEqual(self.listed(), set())


class DoneSweep(Case):
    KEEP = {
        "evidence/run.md",
        "evidence/shot.png",
        "evidence/x.argv",
        "q.sql",
        "proc.sql.yaml",
        "fix.patch",
        "runner.sh",
        "kept-note.md",
        "data.json",
    }
    GONE = {
        "run.argv",
        "claude.prompt",
        "node_modules/x/index.js",
        "snap/src/a.ts",
        "stray.py",
        "loose-note.md",
        "tool.zip",
        ".DS_Store",
        "scratch-1/out.txt",
        "lib.pyc",
        "tool",
    }

    def setUp(self):
        super().setUp()
        self.add("t", "b", "1.1")
        self.dir = self.d("t", "b", "1.1")
        for rel in self.KEEP | self.GONE:
            self.touch(os.path.join(self.dir, rel))
        Path(os.path.join(self.dir, "tool")).write_bytes(b"\xcf\xfa\xed\xfe" + bytes(64))
        self.touch(os.path.join(self.dir, "evidence", "run.md"), "ran runner.sh\n")
        self.touch(os.path.join(self.ws, "docs", "t", "n.md"), "see kept-note.md\n")

    def files(self, base):
        return {str(p.relative_to(base)) for p in Path(base).rglob("*") if p.is_file()}

    def test_done_keeps_evidence_and_reusable_files_and_deletes_the_rest(self):
        out = self.ok("mv", "1.1", "done").stdout
        self.assertEqual(self.files(self.dir), self.KEEP)
        self.assertIn(f"swept: {len(self.GONE)} entries", out)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "snap")))

    def test_a_landed_items_patch_goes_since_git_holds_it(self):
        self.q("update item set landed = 'abc' where id = '1.1'")
        self.ok("mv", "1.1", "done")
        self.assertNotIn("fix.patch", self.files(self.dir))

    def test_done_with_a_reason_sweeps_too(self):
        self.ok("mv", "1.1", "done", "--reason", "wont do")
        self.assertEqual(self.files(self.dir), self.KEEP)

    def test_a_file_the_evidence_path_names_is_kept(self):
        self.ok("mv", "1.1", "in progress", "--evidence", os.path.join(self.dir, "stray.py"))
        self.ok("mv", "1.1", "done")
        self.assertIn("stray.py", self.files(self.dir))

    def test_a_file_a_projects_own_docs_link_is_kept(self):
        self.touch(os.path.join(self.dir, "research.md"))
        self.touch(
            os.path.join(self.ws, "source", "repo", "apps", "x", "docs", "log.md"),
            "[r](../../../../../.workspace/board/artifacts/t/b/1.1/research.md)\n",
        )
        self.ok("mv", "1.1", "done")
        self.assertIn("research.md", self.files(self.dir))

    def test_a_nested_items_folder_is_left_alone(self):
        self.add("t", "b", "1.1/sub")
        self.touch(os.path.join(self.dir, "sub", "run.argv"))
        self.ok("mv", "1.1", "done")
        self.assertIn("sub/run.argv", self.files(self.dir))

    def test_a_broken_link_and_an_unreadable_file_never_stop_the_move_to_done(self):
        os.symlink(os.path.join(self.t, "gone"), os.path.join(self.dir, "evidence", "dead.log"))
        odd = os.path.join(self.dir, "odd")
        self.touch(odd)
        os.chmod(odd, 0)
        self.addCleanup(os.chmod, odd, 0o644)
        self.ok("mv", "1.1", "done")
        self.assertEqual(self.status("1.1"), "done/")
        self.assertTrue(os.path.exists(odd))

    def test_empty_folders_of_the_evidence_and_a_nested_item_stay(self):
        self.add("t", "b", "1.1/sub")
        for rel in ("evidence/shots-2", "sub/evidence"):
            os.makedirs(os.path.join(self.dir, rel))
        self.ok("mv", "1.1", "done")
        self.assertTrue(os.path.isdir(os.path.join(self.dir, "evidence", "shots-2")))
        self.assertTrue(os.path.isdir(os.path.join(self.dir, "sub", "evidence")))

    def test_a_named_pipe_in_the_folder_never_hangs_the_move_to_done(self):
        pipe = os.path.join(self.dir, "pipe")
        os.mkfifo(pipe)
        self.ok("mv", "1.1", "done", timeout=20)
        self.assertTrue(os.path.exists(pipe))

    def test_a_named_file_with_a_space_in_its_name_is_kept(self):
        self.touch(os.path.join(self.dir, "my notes.md"))
        self.touch(os.path.join(self.dir, "evidence", "run.md"), "ran runner.sh, see my notes.md\n")
        self.ok("mv", "1.1", "done")
        self.assertIn("my notes.md", self.files(self.dir))

    def test_a_script_a_kept_note_names_is_kept(self):
        for note in ("audit.md", "notes/audit.md"):
            with self.subTest(note):
                self.touch(os.path.join(self.dir, note), "proof runner: live-kb.sh\n")
                self.touch(os.path.join(self.dir, "live-kb.sh"))
                self.touch(os.path.join(self.dir, "evidence", "run.md"), "ran runner.sh, see audit.md\n")
                self.ok("mv", "1.1", "done")
                self.assertLessEqual({note, "live-kb.sh"}, self.files(self.dir))
                self.ok("mv", "1.1", "in progress")
                os.remove(os.path.join(self.dir, note))

    def test_a_kept_note_with_a_space_in_its_name_keeps_what_it_names(self):
        self.touch(os.path.join(self.dir, "my notes.md"), "proof runner: spaced-kb.sh\n")
        self.touch(os.path.join(self.dir, "spaced-kb.sh"))
        self.touch(os.path.join(self.dir, "evidence", "run.md"), "ran runner.sh, see my notes.md\n")
        self.ok("mv", "1.1", "done")
        self.assertLessEqual({"my notes.md", "spaced-kb.sh"}, self.files(self.dir))

    def test_a_note_inside_a_swept_folder_keeps_nothing(self):
        for folder in ("node_modules/x", "scratch-1"):
            with self.subTest(folder):
                self.touch(os.path.join(self.dir, folder, "README.md"), "see stray.py and loose-note.md\n")
                self.touch(os.path.join(self.dir, "evidence", "run.md"), "ran runner.sh, see README.md\n")
                self.ok("mv", "1.1", "done")
                self.assertEqual(self.files(self.dir) & {"stray.py", "loose-note.md"}, set())
                self.ok("mv", "1.1", "in progress")
                for rel in ("stray.py", "loose-note.md"):
                    self.touch(os.path.join(self.dir, rel))

    def test_a_file_that_cannot_be_deleted_stays_and_the_rest_go(self):
        locked = os.path.join(self.dir, "locked")
        self.touch(os.path.join(locked, "run.argv"))
        os.chmod(locked, 0o555)
        self.addCleanup(os.chmod, locked, 0o755)
        self.ok("mv", "1.1", "done")
        self.assertEqual(self.files(self.dir), self.KEEP | {"locked/run.argv"})

    @unittest.skipUnless(hasattr(os, "chflags"), "file flags are BSD and macOS only")
    def test_a_locked_file_stays_and_the_rest_go(self):
        locked = os.path.join(self.dir, "run.argv")
        os.chflags(locked, stat.UF_IMMUTABLE)
        self.addCleanup(os.chflags, locked, 0)
        self.ok("mv", "1.1", "done")
        self.assertEqual(self.files(self.dir), self.KEEP | {"run.argv"})

    def test_an_open_move_sweeps_nothing(self):
        self.ok("mv", "1.1", "in review")
        self.assertEqual(self.files(self.dir), self.KEEP | self.GONE)


class Page(Case):
    def data(self):
        html = Path(os.path.join(self.ws, "board.html")).read_text()
        m = re.search(r'<script id="board-data" type="application/json">(.*?)</script>', html, re.S)
        return html, json.loads(m.group(1))

    def listing(self, iid):
        d = self.data()[1]
        det = next(i for i in d["items"] if i["id"] == iid)["detail"]
        far = d["linked"].get(det.get("linked"), [{}, 0])[0]
        return [
            (folder + "/" if folder else "") + name
            for groups in (det.get("evidence", {}), far, det.get("artifacts", {}))
            for folder, fs in groups.items()
            for name, _ in fs
        ]

    def test_a_title_holding_a_closing_script_tag_cannot_break_out_of_the_embedded_data(self):
        self.ok("add", "t", "b", "H-1", "--title", "a </script> title")
        self.assertNotIn("a </script> title", Path(self.ws, "board.html").read_text())
        self.assertEqual(self.data()[1]["items"][0]["title"], "a </script> title")

    def test_a_board_outside_workspace_gets_no_board_html(self):
        root = os.path.join(self.t, "plain", "board")
        self.ok("add", "t", "b", "H-1", "--title", "h", root=root)
        self.ok("view", root=root)
        self.assertEqual([f for _, _, fs in os.walk(self.t) for f in fs if f == "board.html"], [])

    def test_a_dangling_link_an_unreadable_file_and_a_fifo_in_an_item_folder_leave_the_page_build_alone(self):
        self.ok("add", "t", "b", "H-1", "--title", "h")
        item = self.d("t", "b", "H-1")
        os.makedirs(item)
        os.symlink(os.path.join(self.ws, "gone"), os.path.join(item, "dangling"))
        locked = os.path.join(item, "locked.md")
        Path(locked).write_text("secret")
        os.chmod(locked, 0)
        self.addCleanup(os.chmod, locked, stat.S_IRUSR | stat.S_IWUSR)
        os.mkfifo(os.path.join(item, "pipe"))
        self.ok("view", timeout=30)
        names = self.listing("H-1")
        self.assertIn("locked.md", names)
        self.assertNotIn("pipe", names)

    def test_evidence_stays_listed_when_the_item_folder_holds_more_files_than_the_page_lists(self):
        self.ok("add", "t", "b", "H-1", "--title", "h")
        item = self.d("t", "b", "H-1")
        for i in range(101):
            self.touch(os.path.join(item, "bulk", f"f{i}.txt"), "")
        self.touch(os.path.join(item, "evidence", "run.md"), "proof")
        self.ok("view")
        self.assertIn("evidence/run.md", self.listing("H-1"))

    def test_a_draft_named_file_is_never_listed(self):
        self.ok("add", "t", "b", "H-1", "--title", "h")
        self.touch(os.path.join(self.d("t", "b", "H-1"), "draft-notes.md"))
        self.touch(os.path.join(self.d("t", "b", "H-1"), "notes.md"))
        self.ok("view")
        self.assertEqual(self.listing("H-1"), ["notes.md"])

    def test_a_park_card_named_as_the_evidence_path_is_not_shown_as_evidence(self):
        self.touch(os.path.join(self.ws, "t.prompt.md"), "card")
        self.ok("add", "t", "b", "H-1", "--title", "h")
        self.ok(
            "mv",
            "H-1",
            "in-progress",
            "--evidence",
            os.path.relpath(os.path.join(self.ws, "t.prompt.md"), self.d("t", "b", "H-1")),
        )
        self.assertEqual([n for n in self.listing("H-1") if "prompt" in n], [])

    def test_an_evidence_path_above_the_item_folder_lists_no_sibling_s_files(self):
        self.ok("add", "t", "b", "H-1", "--title", "h")
        self.ok("add", "t", "b", "H-2", "--title", "sibling")
        self.touch(os.path.join(self.d("t", "b", "H-1"), "own.md"))
        self.touch(os.path.join(self.d("t", "b", "H-2"), "s.md"))
        self.ok("mv", "H-1", "in-progress", "--evidence", "..")
        self.assertEqual(self.listing("H-1"), ["own.md"])


class LogArchive(Case):
    def item(self, iid, notes=3, status="done", days=30, topic="z"):
        self.add(topic, "c", iid)
        for n in range(notes):
            self.ok("log", iid, f"note {n} of {iid}")
        self.q(f"update item set status = '{status}', since = '{ago(days)}' where id = '{iid}'")

    def lines(self, iid):
        return [x for x in self.ok("show", iid).stdout.splitlines() if x.startswith("- ")]

    def main_rows(self, iid):
        return self.q(f"select count(*) from log where item = '{iid}'")[0][0]

    def test_an_item_done_30_days_ago_leaves_board_db_and_show_prints_its_whole_log_in_order(self):
        self.item("L-old")
        before = self.lines("L-old")
        self.ok("compact")
        self.assertEqual(self.main_rows("L-old"), 0)
        self.assertEqual(self.lines("L-old"), before)

    def test_an_item_done_29_days_ago_and_an_open_item_keep_their_log_in_board_db(self):
        self.item("L-young", days=29)
        self.item("L-open", status="in progress", days=90)
        self.ok("compact")
        self.assertEqual((self.main_rows("L-young"), self.main_rows("L-open")), (4, 4))

    def test_dry_run_moves_nothing(self):
        self.item("L-old")
        out = self.ok("compact", "--dry-run").stdout
        self.assertIn("would archive 4 log rows", out)
        self.assertEqual(self.main_rows("L-old"), 4)
        self.assertFalse(os.path.exists(os.path.join(self.r, "archive.db")))

    def test_find_still_finds_a_word_only_an_archived_row_holds(self):
        self.item("L-old")
        self.ok("compact")
        self.assertIn("L-old", self.ok("find", "note", "2", "of").stdout)

    def test_an_item_reopened_after_the_move_shows_the_archived_rows_before_the_new_ones(self):
        self.item("L-old")
        self.ok("compact")
        self.ok("mv", "L-old", "in-progress", "--note", "reopened")
        self.ok("log", "L-old", "after reopen")
        lines = self.lines("L-old")
        self.assertEqual(len(lines), 6)
        self.assertIn("note 2 of L-old", lines[3])
        self.assertIn("reopened", lines[4])
        self.assertIn("after reopen", lines[5])

    def test_a_second_run_moves_nothing_more_and_keeps_the_history(self):
        self.item("L-old")
        self.ok("compact")
        before = self.lines("L-old")
        self.assertIn("archived 0 log rows", self.ok("compact").stdout)
        self.assertEqual(self.lines("L-old"), before)

    def test_renaming_an_archived_item_or_its_topic_keeps_its_history(self):
        self.item("L-old")
        self.ok("compact")
        self.ok("rename", "L-old", "L-new")
        self.ok("topic", "z", "--rename", "y")
        lines = self.lines("L-new")
        self.assertEqual(len(lines), 6)
        self.assertIn("note 0 of L-old", lines[1])

    def test_rm_of_a_topic_drops_its_archived_rows_so_a_new_topic_of_that_name_starts_empty(self):
        self.item("L-old")
        self.ok("compact")
        self.ok("rm", "z")
        self.add("z", "c", "L-old")
        self.assertEqual(len(self.lines("L-old")), 1)

    def test_board_db_shrinks_once_the_rows_move(self):
        for i in range(40):
            self.add("z", "c", f"L-{i}")
        self.q("update log set note = '" + "x" * 4000 + "'; update item set status = 'done', since = '2026-01-01';")
        size = os.path.getsize(os.path.join(self.r, "board.db"))
        self.ok("compact")
        self.assertLess(os.path.getsize(os.path.join(self.r, "board.db")), size / 2)


if __name__ == "__main__":
    unittest.main()
