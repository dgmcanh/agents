#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""_common.shell_commands on empty arguments, which are words and end no command. Run: uv run hooks/tests/test_shell_commands.py"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import shell_commands  # noqa: E402

CASES = [
    ("sed -i '' 's/a/b/' x.yaml", [["sed", "-i", "", "s/a/b/", "x.yaml"]]),
    ("sh -c \"sed -i '' s/a/b/ x.yaml\"", [["sed", "-i", "", "s/a/b/", "x.yaml"]]),
    ("echo ''; rm x", [["echo", ""], ["rm", "x"]]),
    # an empty word is never the command: one that comes right after sudo's empty prompt is still read
    ("sudo -p '' rm x", [["rm", "x"]]),
    ("sudo -Sp '' rm x", [["rm", "x"]]),
    ("sudo -p'' rm x", [["rm", "x"]]),
    ("sudo --prompt '' rm x", [["rm", "x"]]),
]


class ShellCommands(unittest.TestCase):
    def test_an_empty_argument_is_a_word_of_its_command(self):
        for command, expected in CASES:
            with self.subTest(command=command):
                self.assertEqual([words for words, _ in shell_commands(command)], expected)


if __name__ == "__main__":
    unittest.main()
