"""The independence check flags a tool named outside its owners and a tool part naming another part, and nothing else."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("pi", Path(__file__).with_name("part-independence.py"))
pi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pi)


def tree(root, files):
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)


class Independence(unittest.TestCase):
    def run_on(self, files):
        with tempfile.TemporaryDirectory() as d:
            tree(Path(d), {"tools.toml": '[owners]\nqboard = "board"\nprok = ["prok-glue"]\n', **files})
            return [h.split("\t")[:3] for h in pi.hits([d])]

    def test_a_tool_named_by_its_owner_or_glue_part_passes(self):
        self.assertEqual(
            self.run_on(
                {
                    "board/part.toml": 'name = "board"\nneeds = ["core"]\n',
                    "board/rules/board.md": "Use qboard add.\n",
                    "prok-glue/part.toml": 'name = "prok-glue"\n',
                    "prok-glue/rules/r.md": "Run Prok first.\n",
                    "core/part.toml": 'name = "core"\n',
                }
            ),
            [],
        )

    def test_a_tool_named_elsewhere_is_flagged_in_any_case_but_not_inside_a_longer_word(self):
        got = self.run_on(
            {
                "board/part.toml": 'name = "board"\n',
                "writing/part.toml": 'name = "writing"\n',
                "writing/rules/w.md": "File it with QBoard.\nSee prok-integration and qboards.\n",
                "writing/evals/cases/x/fixture/a.md": "qboard in a fixture\n",
            }
        )
        self.assertEqual(got, [["writing", "rules/w.md:1", "qboard"]])

    def test_a_generic_part_needing_or_naming_a_tool_part_is_flagged(self):
        got = self.run_on(
            {
                "board/part.toml": 'name = "board"\n',
                "done-gate/part.toml": 'name = "done-gate"\nneeds = ["board", "writing"]\n',
                "done-gate/rules/d.md": "See .claude/parts/board/rules/board.md and `writing`.\n",
                "writing/part.toml": 'name = "writing"\n',
            }
        )
        self.assertEqual(got, [["done-gate", "part.toml", "needs board"], ["done-gate", "rules/d.md:1", "board"]])

    def test_a_generic_part_naming_a_tool_parts_skill_is_flagged(self):
        got = self.run_on(
            {
                "board/part.toml": 'name = "board"\n[[skill]]\npath = "skills/park"\n',
                "writing/part.toml": 'name = "writing"\n',
                "writing/rules/w.md": "Park it with the `park` skill.\nA park card.\n",
            }
        )
        self.assertEqual(got, [["writing", "rules/w.md:1", "board"]])

    def test_a_tool_part_naming_a_generic_part_is_flagged_but_not_a_base_part(self):
        got = self.run_on(
            {
                "board/part.toml": 'name = "board"\nneeds = ["python-uv", "writing"]\n',
                "board/rules/b.md": "Load `writing`; scripts run on `python-uv`.\n",
                "writing/part.toml": 'name = "writing"\n',
                "python-uv/part.toml": 'name = "python-uv"\n',
            }
        )
        self.assertEqual(got, [["board", "part.toml", "needs writing"], ["board", "rules/b.md:1", "writing"]])

    def test_a_glue_part_may_name_the_parts_it_shares_a_tool_with(self):
        with tempfile.TemporaryDirectory() as d:
            tree(
                Path(d),
                {
                    "tools.toml": '[owners]\nqboard = ["board", "glue"]\npeerctl = ["peers", "glue"]\n',
                    "board/part.toml": 'name = "board"\n',
                    "peers/part.toml": 'name = "peers"\n',
                    "glue/part.toml": 'name = "glue"\nneeds = ["board", "peers"]\n',
                    "glue/rules/g.md": "Park with qboard, then stop the peer with peerctl (`board`, `peers`).\n",
                },
            )
            self.assertEqual(pi.hits([d]), [])


if __name__ == "__main__":
    unittest.main()
