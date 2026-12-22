#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""_common.shell_commands on empty arguments, which are words and end no command, and _common.run_text. Run: uv run hooks/tests/test_shell_commands.py"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from _common import run_text, shell_commands  # noqa: E402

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


NOTE = "cat > n.md <<'EOF'\nrm x\nEOF"
RUNS_THE_FILE = [
    "timeout 60 ./n.md",
    "if ./n.md; then :; fi",
    "! ./n.md",
    "env -i ./n.md",
    "T=./n.md; $T",
    'x="$(./n.md)"',
    "make -f n.md",
    "$SHELL n.md",
    "xargs -n1 sh < n.md",
]
RUNS_NOTHING_WRITTEN = [
    'git commit -m "docs: make the rule clear"',
    "ls \\\n  docs/a.md",
    "grep -E 'a|b/c' x",
    "~/.local/bin/als status",
    "chmod 644 n.md; cat ./n.md",
]


class RunText(unittest.TestCase):
    def test_a_call_that_may_run_a_heredoc_body_is_told_from_one_that_stores_it(self):
        for command, runs in [
            (NOTE, False),
            (NOTE + "\ncat a/b.sh c/hooks/d.py; grep x .", False),
            (NOTE + "\nE=/tmp/x; ls $E", False),
            ("bash <<'EOF'\nrm x\nEOF", True),
            (NOTE + "\n. n.md", True),
            (NOTE + "\nX=1 nohup ./n.md", True),
            ("cat > .git/hooks/pre-commit <<'EOF'\nrm x\nEOF", True),
            ("grep '<<EOF' a\nrm x\n" + NOTE.replace("'", ""), True),
            ('git commit -m "a\nb <<EOF c"\nrm x\n' + NOTE.replace("'", ""), True),
            ("ls;# see <<EOF\nrm x\n" + NOTE.replace("'", ""), True),
            *((NOTE + f"\n{c}", True) for c in RUNS_THE_FILE),
            *((NOTE + f"\n{c}", False) for c in RUNS_NOTHING_WRITTEN),
            ('F=$(mktemp); cat > "$F" <<\'EOF\'\nrm x\nEOF\nchmod +x "$F"; "$F"', True),
            ('F=$(mktemp); cat > "$F" <<\'EOF\'\nrm x\nEOF\ncat "$F"', False),
            ("cat > \"$(pwd)/n.md\" <<'EOF'\nrm x\nEOF", False),
            ("cat > ${D}/n.md <<'EOF'\nrm x\nEOF", False),
            ("git commit -m \"$(cat <<'EOF'\nrm x\nEOF\n)\"", False),
        ]:
            with self.subTest(command=command):
                self.assertEqual(run_text(command)[1], runs)

    def test_only_the_substitutions_of_an_unquoted_heredoc_stay_in_the_text(self):
        body = "a $(rm x) `rm y` \\`rm z\\`, rm w\n"
        self.assertEqual(run_text(f"cat <<EOF\n{body}EOF")[0].split(), "cat $(rm x) $(rm y)".split())
        self.assertEqual(run_text(f"cat <<'EOF'\n{body}EOF")[0].split(), ["cat"])


if __name__ == "__main__":
    unittest.main()
