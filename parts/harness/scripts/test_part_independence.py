"""The kind check: a tool part names only the library tool parts it needs, a workflow names only what it needs."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("pi", Path(__file__).with_name("part-independence.py"))
pi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pi)

# ledger brings a rule, so it is no library; lib brings only code
TOOLS = '[tools]\nledger = ["tally"]\nlib = ["libby"]\nrunner = ["run-it"]\n'
BASE = {
    "ledger/part.toml": 'name = "ledger"\n[[rule]]\npath = "rules/r.md"\n',
    "lib/part.toml": 'name = "lib"\n',
    "runner/part.toml": 'name = "runner"\n',
}


def tree(root, files):
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)


class Kinds(unittest.TestCase):
    def run_on(self, files, tools=TOOLS):
        with tempfile.TemporaryDirectory() as d:
            tree(Path(d), {"tools.toml": tools, **BASE, **files})
            return [h.split("\t")[:3] for h in pi.hits([d])]

    def test_a_workflow_naming_only_what_it_needs_passes(self):
        got = self.run_on(
            {
                "flow/part.toml": 'name = "flow"\nneeds = ["ledger", "lib", "prose"]\ntools = ["tally"]\n',
                "flow/rules/f.md": "Run tally add, then libby, then load `prose`.\n",
                "prose/part.toml": 'name = "prose"\n',
            }
        )
        self.assertEqual(got, [])

    def test_a_workflow_naming_a_tool_or_part_outside_its_needs_is_flagged_by_token_in_any_file(self):
        got = self.run_on(
            {
                "flow/part.toml": 'name = "flow"\nneeds = ["prose"]\n',
                "flow/rules/w.md": "File it with TALLY.\nSee tallys, metally and tally_version.\n",
                "flow/hooks/x.py": 'createTallyIssue()\nrun-it now\nload(here, "..", "ledger", \'runner\')\nsay("a ledger")\nt["ledger"]\n{"ledger": 1}\nif p == "ledger":\nx = ["a", "ledger"]\ny = ["ledger"]\n    "ledger": 2,\n',
                "flow/evals/cases/c/fixture/a.md": "keep .tally-band\n",
                "flow/scripts/package-lock.json": '"integrity": "sha512-VLtallyIWNM6ELQ=="\n',
                "prose/part.toml": 'name = "prose"\nneeds = ["ledger"]\n',
            }
        )
        self.assertEqual(
            got,
            [
                ["flow", "evals/cases/c/fixture/a.md:1", "ledger"],
                ["flow", "hooks/x.py:1", "ledger"],
                ["flow", "hooks/x.py:2", "runner"],
                ["flow", "hooks/x.py:3", "ledger"],
                ["flow", "hooks/x.py:3", "runner"],
                ["flow", "hooks/x.py:7", "ledger"],
                ["flow", "hooks/x.py:8", "ledger"],
                ["flow", "hooks/x.py:9", "ledger"],
                ["flow", "rules/w.md:1", "ledger"],
            ],
        )

    def test_a_hyphenated_alias_matches_only_whole(self):
        got = self.run_on(
            {
                "flow/part.toml": 'name = "flow"\n',
                "flow/rules/w.md": "run alone, it never ran.\nUse run-it here.\n",
            }
        )
        self.assertEqual(got, [["flow", "rules/w.md:2", "runner"]])

    def test_a_tool_part_may_name_a_library_tool_part_it_needs_and_nothing_else(self):
        got = self.run_on(
            {
                "kit/part.toml": 'name = "kit"\nneeds = ["lib", "ledger"]\n',
                "kit/hooks/k.py": "libby()\nrun-it\n",
                "kit/rules/k.md": "Load `prose` after tally.\n",
                "prose/part.toml": 'name = "prose"\n',
            },
            tools=TOOLS + 'kit = ["kitty"]\n',
        )
        self.assertEqual(
            got,
            [
                ["kit", "hooks/k.py:2", "runner"],
                ["kit", "part.toml", "needs ledger"],
                ["kit", "rules/k.md:1", "ledger"],
                ["kit", "rules/k.md:1", "prose"],
            ],
        )

    def test_a_skill_named_by_two_parts_is_no_mention(self):
        got = self.run_on(
            {
                "ledger/part.toml": 'name = "ledger"\n[[skill]]\npath = "skills/stow"\n[[skill]]\npath = "skills/notes"\n',
                "prose/part.toml": 'name = "prose"\n[[skill]]\npath = "skills/notes"\n',
                "flow/part.toml": 'name = "flow"\n',
                "flow/rules/w.md": "Stow it with the `stow` skill.\nA card, kept by the `notes` skill.\n",
            }
        )
        self.assertEqual(got, [["flow", "rules/w.md:1", "ledger"]])

    def test_a_part_naming_a_role_must_need_or_provide_it(self):
        says = "Pay at the cash desk.\n"
        got = self.run_on(
            {
                "bare/part.toml": 'name = "bare"\n',
                "bare/rules/w.md": says,
                "maybe/part.toml": 'name = "maybe"\nneeds = ["?cash-desk"]\n',
                "maybe/rules/w.md": says,
                "must/part.toml": 'name = "must"\nneeds = ["cash-desk"]\n',
                "must/rules/w.md": says,
                "ledger/part.toml": 'name = "ledger"\nprovides = ["cash-desk"]\n[[rule]]\npath = "rules/r.md"\n',
                "ledger/rules/r.md": says,
                "lib/part.toml": 'name = "lib"\nneeds = ["?cash-desk"]\n',
                "lib/rules/r.md": says,
                "runner/rules/r.md": says,
            },
            tools=TOOLS + '[roles]\ncash-desk = ["cash desk"]\n',
        )
        self.assertEqual(got, [["bare", "rules/w.md:1", "cash-desk"], ["runner", "rules/r.md:1", "cash-desk"]])

    def test_a_role_no_tools_file_lists_is_flagged_where_it_is_provided_or_needed(self):
        got = self.run_on(
            {
                "ledger/part.toml": 'name = "ledger"\nprovides = ["till"]\n',
                "maybe/part.toml": 'name = "maybe"\nneeds = ["?chat"]\n',
                "must/part.toml": 'name = "must"\nneeds = ["till"]\n',
            },
            tools=TOOLS + '[roles]\ncash-desk = ["cash desk"]\n',
        )
        self.assertEqual(
            got,
            [
                ["ledger", "part.toml", "unlisted role till"],
                ["maybe", "part.toml", "unlisted role chat"],
                ["must", "part.toml", "unlisted role till"],
            ],
        )

    def test_a_needs_cycle_and_a_shared_alias_are_flagged(self):
        got = self.run_on(
            {
                "a/part.toml": 'name = "a"\nneeds = ["b"]\n',
                "b/part.toml": 'name = "b"\nneeds = ["a"]\n',
            },
            tools=TOOLS + 'dup = ["tally"]\n',
        )
        self.assertIn(["a", "part.toml", "needs cycle a -> b -> a"], got)
        self.assertIn(["dup", "tools.toml", "alias tally also names ledger"], got)


if __name__ == "__main__":
    unittest.main()
