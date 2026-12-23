#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Drives hunt_ledger.py on a temp git repo and a temp hunt folder: the critical paths only.
Usage: test_hunt_ledger.py (HUNT_LEDGER=<path> points it at a copy of the subject)"""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
SUBJECT = os.environ.get("HUNT_LEDGER", str(HERE / "hunt_ledger.py"))
LENSES = "rule,money"


def tsv(*rows):
    return "".join("\t".join(r) + "\n" for r in rows)


def run(*args):
    r = subprocess.run([sys.executable, SUBJECT, *args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def git(repo, *args):
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True
    )


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.repo = self.tmp / "repo"
        for name in ("svc/src/pay.controller.ts", "svc/src/pay.handler.ts", "svc/src/types.ts", "svc/src/äö.ts",
                     "svc/src/pay.handler.spec.ts", "other/x.ts"):  # fmt: skip
            p = self.repo / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("x\n")
        git(self.repo, "init", "-q")
        self.commit("init")
        self.hunt = self.tmp / "items" / "hunt-svc"
        self.area = self.tmp / "items" / "hunt-svc-A"

    def commit(self, msg):
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", msg)

    def manifest(self, *extra, hunt=None):
        return run("manifest", str(self.repo / "svc"), str(hunt or self.hunt), *extra)

    def set_areas(self):
        m = self.hunt / "manifest.tsv"
        m.write_text(m.read_text().replace("\n-\t", "\nA\t"))

    def check(self, *extra, lenses=LENSES):
        return run("check", str(self.hunt), "--lenses", lenses, *extra)

    def write_good(self):
        """A complete hunt of area A over three files, one lead with an issue behind it."""
        self.manifest_after_change()
        self.area.mkdir(parents=True, exist_ok=True)
        (self.area / "entry-points.tsv").write_text(
            tsv(
                ("id", "kind", "entry", "where", "cases"),
                ("E1", "route", "POST /pay", "src/pay.controller.ts:10", "P01"),
            )
        )
        (self.area / "leads.tsv").write_text(
            tsv(
                ("entry", "lens", "answer", "where", "claim", "case", "outcome"),
                ("E1", "rule", "lead", "src/pay.handler.ts:20", "a second pay is booked twice", "P02", "A-1"),
                ("E1", "money", "none", "", "", "", ""),
            )
        )
        (self.area / "coverage.tsv").write_text(
            tsv(
                ("path", "status", "by"),
                ("src/pay.controller.ts", "driven", "P01"),
                ("src/pay.handler.ts", "driven", "P02"),
                ("src/types.ts", "read", "constants only"),
                ("src/äö.ts", "read", "constants only"),
            )
        )
        (self.area / "issues.tsv").write_text(
            tsv(
                ("id", "class", "severity", "verdict", "reason", "known", "where", "what", "rule", "who", "proof",
                 "refuter", "score"),
                ("A-1", "rule", "high", "valid", "impact", "", "src/pay.handler.ts:20", "booked twice",
                 "one booking per order", "shop checkout", "P02", "reviewer run 1", "96"),
            )
        )  # fmt: skip
        (self.hunt / "rules.tsv").write_text(
            tsv(("id", "rule", "source", "area"), ("X1", "one booking per order", "spec 3.1", "A"))
        )
        (self.area / "rule-answers.tsv").write_text(
            tsv(("id", "where", "outcome"), ("X1", "src/pay.handler.ts:20", ""))
        )

    def manifest_after_change(self):
        self.manifest()
        self.set_areas()

    def edit(self, rel, old, new):
        p = self.tmp / "items" / rel
        text = p.read_text()
        self.assertIn(old, text)
        p.write_text(text.replace(old, new))

    def breaks(self, expected, rel, old, new):
        self.write_good()
        self.edit(rel, old, new)
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn(expected, out)


class Manifest(Base):
    def test_lists_tracked_files_of_the_target_only_and_not_tests(self):
        code, out = self.manifest()
        m = (self.hunt / "manifest.tsv").read_text()
        self.assertEqual(code, 0, out)
        for p in ("src/pay.controller.ts", "src/pay.handler.ts", "src/types.ts", "src/äö.ts"):
            self.assertIn(f"-\t{p}\n", m)
        self.assertNotIn("spec.ts", m)
        self.assertNotIn("x.ts", m)

    def test_exclude_adds_to_the_test_globs_never_replaces_them(self):
        self.manifest("--exclude", "src/types.ts")
        body = (self.hunt / "manifest.tsv").read_text().split("\n", 1)[1]
        self.assertIn("pay.handler.ts", body)
        self.assertNotIn("types.ts", body)
        self.assertNotIn("spec.ts", body)

    def test_second_run_stays_on_the_first_commit_and_keeps_the_areas(self):
        self.manifest()
        self.set_areas()
        first = subprocess.run(
            ["git", "-C", str(self.repo), "rev-parse", "HEAD"], capture_output=True, text=True
        ).stdout.strip()
        (self.repo / "svc/src/new.ts").write_text("n\n")
        git(self.repo, "rm", "-q", "svc/src/types.ts")
        self.commit("second")
        self.manifest()
        m = (self.hunt / "manifest.tsv").read_text()
        self.assertIn(f"commit={first}", m)
        self.assertIn("A\tsrc/types.ts\n", m)
        self.assertNotIn("new.ts", m)

    def test_head_moves_the_commit_keeps_areas_drops_removed_files(self):
        self.manifest()
        self.set_areas()
        first = subprocess.run(
            ["git", "-C", str(self.repo), "rev-parse", "HEAD"], capture_output=True, text=True
        ).stdout.strip()
        (self.repo / "svc/src/new.ts").write_text("n\n")
        git(self.repo, "rm", "-q", "svc/src/types.ts")
        self.commit("second")
        self.manifest("--head")
        m = (self.hunt / "manifest.tsv").read_text()
        self.assertIn("A\tsrc/pay.handler.ts\n", m)
        self.assertIn("-\tsrc/new.ts\n", m)
        self.assertNotIn("types.ts", m)
        self.assertNotIn(f"commit={first}", m)


class Check(Base):
    def test_complete_hunt_passes(self):
        self.write_good()
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("A: 4 files", out)

    def test_file_with_no_area_fails(self):
        self.manifest()
        self.area.mkdir(parents=True)
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("no area: src/pay.controller.ts", out)

    def test_manifest_that_misses_a_tracked_file_fails(self):
        self.breaks(
            "tracked at the commit, not in the manifest: src/types.ts", "hunt-svc/manifest.tsv", "A\tsrc/types.ts\n", ""
        )

    def test_file_with_no_coverage_row_fails(self):
        self.breaks(
            "no coverage row: src/types.ts", "hunt-svc-A/coverage.tsv", "src/types.ts\tread\tconstants only\n", ""
        )

    def test_coverage_row_outside_the_area_fails(self):
        self.breaks(
            "coverage row not in the area: src/ghost.ts", "hunt-svc-A/coverage.tsv", "src/types.ts", "src/ghost.ts"
        )

    def test_driven_file_naming_no_case_fails(self):
        self.breaks(
            "coverage row with no case or reason: src/pay.handler.ts",
            "hunt-svc-A/coverage.tsv",
            "driven\tP02",
            "driven\t",
        )

    def test_entry_point_with_no_case_fails(self):
        self.breaks("entry point with no case: E1", "hunt-svc-A/entry-points.tsv", ":10\tP01", ":10\t")

    def test_entry_point_outside_the_manifest_fails(self):
        self.breaks(
            "entry point outside the manifest: E1",
            "hunt-svc-A/entry-points.tsv",
            "src/pay.controller.ts:10",
            "src/ghost.ts:10",
        )

    def test_area_with_no_entry_point_fails(self):
        self.breaks(
            "area with no entry point: A",
            "hunt-svc-A/entry-points.tsv",
            "E1\troute\tPOST /pay\tsrc/pay.controller.ts:10\tP01\n",
            "",
        )

    def test_lens_never_answered_fails(self):
        self.breaks("no answer: E1 money", "hunt-svc-A/leads.tsv", "E1\tmoney\tnone\t\t\t\t\n", "")

    def test_lead_with_no_outcome_fails(self):
        self.breaks("lead with no outcome: E1 rule", "hunt-svc-A/leads.tsv", "\tA-1\n", "\t\n")

    def test_lead_naming_a_missing_issue_fails(self):
        self.breaks("lead names a missing issue: A-9", "hunt-svc-A/leads.tsv", "\tA-1\n", "\tA-9\n")

    def test_lead_ended_as_spec_question_fails(self):
        self.breaks("spec-question is no outcome: E1 rule", "hunt-svc-A/leads.tsv", "\tA-1\n", "\tspec-question\n")

    def test_valid_issue_with_no_refuter_fails(self):
        self.breaks("A-1 has no refuter", "hunt-svc-A/issues.tsv", "reviewer run 1", "")

    def test_valid_issue_with_no_proof_fails(self):
        self.breaks("A-1 has no proof", "hunt-svc-A/issues.tsv", "\tP02\treviewer", "\t\treviewer")

    def test_rule_the_area_never_answered_fails(self):
        self.breaks("rule with no answer: X1", "hunt-svc-A/rule-answers.tsv", "X1\tsrc/pay.handler.ts:20\t\n", "")

    def test_rule_with_no_branch_naming_no_issue_fails(self):
        self.breaks(
            "rule with no branch names no issue: X1",
            "hunt-svc-A/rule-answers.tsv",
            "src/pay.handler.ts:20",
            "no branch",
        )

    def test_no_rule_issue_with_no_severity_fails(self):
        self.breaks(
            "A-1 has no severity", "hunt-svc-A/issues.tsv", "\thigh\tvalid\timpact", "\t\tnot-verified\tno-rule"
        )

    def test_unknown_verdict_fails(self):
        self.breaks("unknown verdict 'real'", "hunt-svc-A/issues.tsv", "\tvalid\t", "\treal\t")

    def test_verdict_with_the_reason_of_another_verdict_fails(self):
        self.breaks(
            "unknown reason 'latent' for invalid: A-1", "hunt-svc-A/issues.tsv", "valid\timpact", "invalid\tlatent"
        )

    def test_known_row_needs_no_proof_of_its_own(self):
        self.write_good()
        self.edit("hunt-svc-A/issues.tsv", "impact\t\tsrc", "impact\tD-7\tsrc")
        self.edit("hunt-svc-A/issues.tsv", "shop checkout\tP02\treviewer run 1", "\t\t")
        code, out = self.check()
        self.assertEqual(code, 0, out)

    def test_no_reach_row_closes_only_with_its_search_and_refuter(self):
        self.write_good()
        self.edit("hunt-svc-A/issues.tsv", "\thigh\tvalid\timpact", "\t\tinvalid\tno-reach")
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.edit("hunt-svc-A/issues.tsv", "no-reach\t\tsrc/pay.handler.ts:20", "no-reach\t\t")
        self.edit("hunt-svc-A/issues.tsv", "shop checkout\tP02\treviewer run 1", "\t\t")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        for field in ("where", "who", "proof", "refuter"):
            self.assertIn(f"A-1 has no {field}", out)

    def test_rule_with_no_area_fails(self):
        self.breaks("rule with no area: X1", "hunt-svc/rules.tsv", "\tA\n", "\t-\n")

    def test_rule_answered_with_neither_path_line_nor_no_branch_fails(self):
        self.breaks(
            "rule with an unknown where 'none': X1", "hunt-svc-A/rule-answers.tsv", "src/pay.handler.ts:20", "none"
        )

    def test_lead_for_an_unknown_entry_point_fails(self):
        self.breaks("lead for an unknown entry point: E9", "hunt-svc-A/leads.tsv", "E1\tmoney", "E9\tmoney")

    def test_hunt_with_no_rules_file_fails(self):
        self.write_good()
        (self.hunt / "rules.tsv").unlink()
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("no rules.tsv", out)

    def test_area_folder_no_manifest_row_names_fails(self):
        self.write_good()
        z = self.tmp / "items" / "hunt-svc-Z"
        z.mkdir()
        (z / "entry-points.tsv").write_text(
            tsv(("id", "kind", "entry", "where", "cases"), ("E7", "route", "GET /z", "src/pay.controller.ts:30", "Z01"))
        )
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("folder of no area: hunt-svc-Z", out)

    def test_area_with_no_folder_fails_and_area_flag_checks_one_area(self):
        self.write_good()
        m = self.hunt / "manifest.tsv"
        m.write_text(m.read_text().replace("A\tsrc/types.ts", "B\tsrc/types.ts"))
        self.edit("hunt-svc-A/coverage.tsv", "src/types.ts\tread\tconstants only\n", "")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("area B: no folder hunt-svc-B", out)
        code, out = self.check("--area", "A")
        self.assertEqual(code, 0, out)

    def test_contract_answer_needs_a_caller_row(self):
        self.write_good()
        with open(self.area / "leads.tsv", "a") as f:
            f.write(tsv(("E1", "contract", "none", "", "", "", "")))
        code, out = self.check(lenses="rule,money,contract")
        self.assertEqual(code, 1, out)
        self.assertIn("no caller row: E1", out)
        (self.area / "callers.tsv").write_text(
            tsv(("entry", "caller", "sends"), ("E1", "shop/src/checkout.ts:40", "amount"))
        )
        code, out = self.check(lenses="rule,money,contract")
        self.assertEqual(code, 0, out)

    def test_record_is_asked_the_data_lens_only(self):
        self.write_good()
        with open(self.area / "entry-points.tsv", "a") as f:
            f.write(tsv(("K1", "record", "mandates", "src/types.ts:1", "Q01")))
        code, out = self.check(lenses="rule,money,data")
        self.assertEqual(code, 1, out)
        self.assertIn("no answer: K1 data", out)
        self.assertNotIn("no answer: K1 rule", out)
        self.assertNotIn("no answer: E1 data", out)


if __name__ == "__main__":
    unittest.main()
