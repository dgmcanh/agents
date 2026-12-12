#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""_common.git_lines against str.splitlines(): the same lines, each with git's line number. Run: uv run hooks/tests/test_git_lines.py"""

import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "core", "hooks"))
from _common import git_lines  # noqa: E402

BREAKS = ["\n", "\r\n", "\r", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85", " ", " "]


def expected(text):
    """Each line str.splitlines() sees, with 1 + the \\n count before it, as git numbers it."""
    out, before = [], 0
    for piece in text.splitlines(keepends=True):
        line = piece.splitlines()[0] if piece.splitlines() else ""
        out.append((text.count("\n", 0, before) + 1, line))
        before += len(piece)
    return out


class GitLines(unittest.TestCase):
    def test_each_break_ends_a_line_on_its_git_line(self):
        for brk in BREAKS:
            for text in (f"a{brk}b", f"a{brk}b\n", f"a{brk}\nb", f"a\n{brk}b", f"a{brk}", f"{brk}{brk}a\n"):
                with self.subTest(text=text):
                    self.assertEqual(list(git_lines(text)), expected(text))

    def test_mixed_breaks_match_splitlines(self):
        rng = random.Random(2028)
        for _ in range(20000):
            text = "".join(rng.choice(BREAKS + ["a", "/*", " "]) for _ in range(rng.randint(0, 12)))
            with self.subTest(text=text):
                self.assertEqual(list(git_lines(text)), expected(text))


if __name__ == "__main__":
    unittest.main()
