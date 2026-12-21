"""The independence check flags a tool named outside its owners and a tool part naming another part, and nothing else."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("pi", Path(__file__).with_name("part-independence.py"))
pi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pi)

OWNERS = '[owners]\ntally = "ledger"\nglint = ["glint-glue"]\n'


def tree(root, files):
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)


class Independence(unittest.TestCase):
    def run_on(self, files, owners=OWNERS):
        with tempfile.TemporaryDirectory() as d:
            tree(Path(d), {"tools.toml": owners, **files})
            return [h.split("\t")[:3] for h in pi.hits([d])]

    def test_a_tool_named_by_its_owner_or_glue_part_passes(self):
        self.assertEqual(
            self.run_on(
                {
                    "ledger/part.toml": 'name = "ledger"\nneeds = ["core"]\n',
                    "ledger/rules/r.md": "Use tally add.\n",
                    "glint-glue/part.toml": 'name = "glint-glue"\n',
                    "glint-glue/rules/r.md": "Run Glint first.\n",
                    "core/part.toml": 'name = "core"\n',
                }
            ),
            [],
        )

    def test_a_tool_named_elsewhere_is_flagged_in_any_case_but_not_inside_a_longer_word(self):
        got = self.run_on(
            {
                "ledger/part.toml": 'name = "ledger"\n',
                "prose/part.toml": 'name = "prose"\n',
                "prose/rules/w.md": "File it with TALLY.\nSee tallys, metally and tally_version.\n",
                "prose/rules/x.md": "Run glint-glue.\nCall createTallyIssue.\nKeep .tally-band.\n",
                "prose/evals/cases/x/fixture/a.md": "tally in a fixture\n",
            }
        )
        self.assertEqual(
            got,
            [
                ["prose", "rules/w.md:1", "tally"],
                ["prose", "rules/x.md:1", "glint"],
                ["prose", "rules/x.md:2", "tally"],
                ["prose", "rules/x.md:3", "tally"],
            ],
        )

    def test_a_generic_part_needing_or_naming_a_tool_part_is_flagged(self):
        got = self.run_on(
            {
                "ledger/part.toml": 'name = "ledger"\n',
                "gate/part.toml": 'name = "gate"\nneeds = ["ledger", "prose"]\n',
                "gate/rules/d.md": "See .claude/parts/ledger/rules/r.md and `prose`.\n",
                "prose/part.toml": 'name = "prose"\n',
            }
        )
        self.assertEqual(got, [["gate", "part.toml", "needs ledger"], ["gate", "rules/d.md:1", "ledger"]])

    def test_a_generic_part_naming_a_tool_parts_own_skill_is_flagged_but_not_a_shared_one(self):
        got = self.run_on(
            {
                "ledger/part.toml": 'name = "ledger"\n[[skill]]\npath = "skills/stow"\n[[skill]]\npath = "skills/notes"\n',
                "prose/part.toml": 'name = "prose"\n[[skill]]\npath = "skills/notes"\n',
                "gate/part.toml": 'name = "gate"\n',
                "gate/rules/w.md": "Stow it with the `stow` skill.\nA stow card, kept by the `notes` skill.\n",
            }
        )
        self.assertEqual(got, [["gate", "rules/w.md:1", "ledger"]])

    def test_a_tool_part_naming_a_generic_part_is_flagged_but_not_a_base_part(self):
        got = self.run_on(
            {
                "ledger/part.toml": 'name = "ledger"\nneeds = ["python-uv", "prose"]\n',
                "ledger/rules/b.md": "Load `prose`; scripts run on `python-uv`.\n",
                "prose/part.toml": 'name = "prose"\n',
                "python-uv/part.toml": 'name = "python-uv"\n',
            }
        )
        self.assertEqual(got, [["ledger", "part.toml", "needs prose"], ["ledger", "rules/b.md:1", "prose"]])

    def test_a_glue_part_may_name_the_parts_it_shares_a_tool_with(self):
        got = self.run_on(
            {
                "ledger/part.toml": 'name = "ledger"\n',
                "crew/part.toml": 'name = "crew"\n',
                "glue/part.toml": 'name = "glue"\nneeds = ["ledger", "crew"]\n',
                "glue/rules/g.md": "Park with tally, then stop the peer with glint (`ledger`, `crew`).\n",
            },
            owners='[owners]\ntally = ["ledger", "glue"]\nglint = ["crew", "glue"]\n',
        )
        self.assertEqual(got, [])


if __name__ == "__main__":
    unittest.main()
