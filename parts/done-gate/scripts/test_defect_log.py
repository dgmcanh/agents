#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Critical paths of defect-log.py: no sighting lands unclassed or on a wrong pattern, and stats reads the walk's yield right.

Run: uv run scripts/test_defect_log.py
"""

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = str(pathlib.Path(__file__).resolve().parent / "defect-log.py")
CHECKLIST = """# Self-review checklist

| Class | File | Ask of the diff |
| --- | --- | --- |
| Repo and PR rules | [repo-rules](classes/repo-rules.md) | x |
| Paging and limits | [paging](classes/paging.md) | x |
"""
REPO_RULES = """# Repo and PR rules

| Id | Pattern |
| --- | --- |
| repo-rules-1 | The PR misses a section its template asks for |
| repo-rules-2 | A comment states a fact another repo owns |
"""
PAGING = "# Paging and limits\n\n| Id | Pattern |\n| --- | --- |\n"
OLD = {"date": "2026-11-01", "found_by": "reviewer", "where": "monorepo#4322", "class": "Repo and PR rules"}


class DefectLog(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp())
        folder = self.root / ".workspace" / "self-review"
        (folder / "classes").mkdir(parents=True)
        (folder / "checklist.md").write_text(CHECKLIST)
        (folder / "classes" / "repo-rules.md").write_text(REPO_RULES)
        (folder / "classes" / "paging.md").write_text(PAGING)
        self.log = folder / "defect-log.jsonl"
        self.log.write_text(json.dumps(OLD | {"pattern": "repo-rules-1", "mistake": "No e2e note"}) + "\n")

    def run_cmd(self, *args):
        return subprocess.run([sys.executable, SCRIPT, *args, "--root", str(self.root)], capture_output=True, text=True)

    def add(self, *extra, klass="Repo and PR rules", found_by="reviewer", mistake="The PR has no Cost impact section"):
        args = ["--class", klass, "--where", "terraform#1019", "--found-by", found_by, "--date", "2026-12-09"]
        return self.run_cmd("add", *args, *extra, mistake)

    def lines(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def assert_unchanged(self, p, before):
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(self.log.read_text(), before)

    def test_an_add_with_no_pattern_pick_is_refused_and_lists_the_class_patterns(self):
        before = self.log.read_text()
        p = self.add()
        self.assert_unchanged(p, before)
        self.assertIn("repo-rules-2", p.stdout)

    def test_a_pattern_of_another_class_is_refused(self):
        before = self.log.read_text()
        self.assert_unchanged(self.add("--pattern", "repo-rules-1", klass="Paging and limits"), before)

    def test_a_class_the_checklist_lacks_is_refused(self):
        before = self.log.read_text()
        self.assert_unchanged(self.add("--new", klass="Not a class"), before)

    def test_a_finder_outside_the_list_is_refused(self):
        before = self.log.read_text()
        self.assert_unchanged(self.add("--new", found_by="our reviewer subagent"), before)

    def test_a_date_that_is_not_a_calendar_day_is_refused(self):
        before = self.log.read_text()
        p = self.run_cmd(
            "add", "--class", "Paging and limits", "--where", "x", "--found-by", "walk", "--date", "2026-13-45", "y"
        )
        self.assert_unchanged(p, before)

    def test_a_sighting_on_a_pattern_no_class_file_holds_counts_as_unmatched(self):
        self.log.write_text(json.dumps(OLD | {"pattern": "repo-rules-9", "mistake": "merged away"}) + "\n")
        p = self.run_cmd("list", "--unmatched")
        self.assertIn("merged away", p.stdout)

    def test_a_picked_pattern_appends_one_sighting_and_keeps_the_rest(self):
        before = self.log.read_text()
        p = self.add("--pattern", "repo-rules-1")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(self.log.read_text().startswith(before))
        self.assertEqual(
            self.lines()[-1],
            {
                "date": "2026-12-09",
                "found_by": "reviewer",
                "where": "terraform#1019",
                "class": "Repo and PR rules",
                "pattern": "repo-rules-1",
                "mistake": "The PR has no Cost impact section",
            },
        )

    def test_new_appends_a_sighting_with_no_pattern(self):
        self.assertEqual(self.add("--new").returncode, 0)
        self.assertIsNone(self.lines()[-1]["pattern"])

    def test_a_class_with_no_patterns_takes_the_sighting_at_once(self):
        self.assertEqual(self.add(klass="Paging and limits").returncode, 0)
        self.assertEqual(self.lines()[-1]["class"], "Paging and limits")

    def test_tag_sets_the_pattern_on_the_named_sightings_only(self):
        self.add("--new")
        self.add("--new")
        p = self.run_cmd("tag", "--pattern", "repo-rules-2", "2")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual([s["pattern"] for s in self.lines()], ["repo-rules-1", "repo-rules-2", None])

    def test_tag_with_a_pattern_of_another_class_is_refused(self):
        self.add("--new", klass="Paging and limits", mistake="A filter runs after the limit")
        before = self.log.read_text()
        self.assert_unchanged(self.run_cmd("tag", "--pattern", "repo-rules-2", "2"), before)

    def test_stats_counts_the_walk_yield_over_own_code_only(self):
        self.log.write_text("")
        for who in ["walk", "reviewer", "tester", "bot", "others-pr", "others-pr"]:
            self.add("--new", found_by=who)
        p = self.run_cmd("stats")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("walk yield 1/4 = 25%", p.stdout)

    def test_add_says_a_refresh_is_due_once_unmatched_sightings_pile_up(self):
        for _ in range(29):
            self.add("--new")
        self.assertNotIn("refresh due", self.add("--pattern", "repo-rules-1").stdout)
        self.assertIn("refresh due", self.add("--new").stdout)


if __name__ == "__main__":
    unittest.main()
