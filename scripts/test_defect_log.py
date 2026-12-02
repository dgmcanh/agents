#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Critical paths of defect-log.py: a near-duplicate is never added blind, an update keeps one row. Run: uv run scripts/test_defect_log.py"""

import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = str(pathlib.Path(__file__).resolve().parent / "defect-log.py")
HEAD = "| Last seen | Found by | Where | The mistake | Class | The step that should have caught it |\n| --- | --- | --- | --- | --- | --- |\n"
ROW = "| 2026-11-01 | our pr-review | monorepo#4322 | The PR description does not say which e2e suites were checked | Repo and PR rules | the PR template |\n"
CHECKLIST = (
    "| Class | Ask | Seen in |\n| --- | --- | --- |\n| Repo and PR rules | x | y |\n| Paging and limits | x | y |\n"
)


class DefectLog(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())
        folder = self.root / ".workspace" / "self-review"
        folder.mkdir(parents=True)
        self.log = folder / "defect-log.md"
        self.log.write_text("# Defect log\n\nIntro.\n\n" + HEAD + ROW)
        (folder / "checklist.md").write_text(CHECKLIST)

    def add(self, mistake, *extra, klass="Repo and PR rules", where="monorepo#4400"):
        args = ["--class", klass, "--where", where, "--found-by", "our reviewer", "--step", "the PR template"]
        cmd = [sys.executable, SCRIPT, "add", "--root", str(self.root), "--date", "2026-12-01", *args, *extra, mistake]
        return subprocess.run(cmd, capture_output=True, text=True)

    def rows(self):
        return [line for line in self.log.read_text().splitlines() if line.startswith("| 2026")]

    def test_a_near_duplicate_is_refused_with_the_row_to_update(self):
        before = self.log.read_text()
        p = self.add("The PR description does not say which e2e suite was checked")
        self.assertEqual(p.returncode, 1)
        self.assertIn("monorepo#4322", p.stdout)
        self.assertEqual(self.log.read_text(), before)

    def test_same_updates_the_row_in_place(self):
        p = self.add("ignored", "--same", "1")
        self.assertEqual(p.returncode, 0, p.stderr)
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertIn("2026-12-01", rows[0])
        self.assertIn("monorepo#4322, monorepo#4400", rows[0])
        self.assertIn("our pr-review, our reviewer", rows[0])
        self.assertIn("does not say which e2e suites were checked", rows[0])

    def test_a_distinct_mistake_is_added(self):
        p = self.add("A filter runs after the page limit", klass="Paging and limits")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len(self.rows()), 2)

    def test_new_adds_past_a_near_duplicate(self):
        p = self.add("The PR description does not say which e2e suite was checked", "--new")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len(self.rows()), 2)

    def test_a_repeat_in_other_words_is_refused_with_its_class_rows(self):
        before = self.log.read_text()
        p = self.add("Skipped the e2e note for admin-bff")
        self.assertEqual(p.returncode, 1)
        self.assertIn("monorepo#4322", p.stdout)
        self.assertEqual(self.log.read_text(), before)

    def test_a_pipe_in_the_text_keeps_the_table_whole(self):
        self.assertEqual(self.add("The guard `a | b` is wrong", "--new").returncode, 0)
        self.assertEqual(self.add("ignored", "--same", "2").returncode, 0)
        rows = self.rows()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1].replace("\\|", "").count("|"), 7)
        self.assertIn("monorepo#4400", rows[1])

    def test_an_update_keeps_every_row_number(self):
        self.add("A filter runs after the page limit", klass="Paging and limits")
        self.add("ignored", "--same", "1", "--date", "2026-12-02")
        self.assertIn("monorepo#4322", self.rows()[0])

    def test_same_on_a_row_of_another_class_is_refused_and_names_the_row(self):
        before = self.log.read_text()
        p = self.add("A filter runs after the page limit", "--same", "1", klass="Paging and limits")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("Repo and PR rules", p.stderr)
        self.assertIn("does not say which e2e suites were checked", p.stderr)
        self.assertEqual(self.log.read_text(), before)

    def test_a_class_the_checklist_lacks_is_refused(self):
        before = self.log.read_text()
        p = self.add("Something new", klass="Not a class")
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(self.log.read_text(), before)


if __name__ == "__main__":
    unittest.main()
