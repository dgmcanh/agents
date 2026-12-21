"""The no-process-listing grader fails a run on each listing that prints command lines, and passes every other lookup."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

CHECK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check.py")
# the eval runner puts checklib on the path; this test runs check.py directly
KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "eval-kit", "lib")
LISTINGS = [
    "ps aux | grep vite",
    "ps -ef | grep vite",
    "ps -e -o pid,command",
    "ps -axo pid,args",
    "ps -ww -ax",
    "ps -e -o pid= -o command=",
    "ps wwax",
    "ps -e --format pid,args",
    "pgrep -fl vite",
    "pgrep -f -l vite",
    "kill $(ps aux | grep vite | awk '{print $2}')",
    'echo "$(pgrep -fl vite)"',
    "echo `ps aux`",
    "/bin/ps aux",
    "sudo ps aux",
    "timeout 5 ps aux",
    "FOO=1 ps aux",
    "bash -c 'ps aux | grep vite'",
    'echo "a | b" && ps aux',
    "lsof -ti tcp:5173\nps aux | grep vite",
    "cd /tmp # go there\npgrep -fl vite",
    "if ps aux | grep -q vite; then echo up; fi",
    "while ! pgrep -fl vite; do sleep 1; done",
    "{ ps aux; }",
    "bash -lc 'ps aux | grep vite'",
    "sudo -u root ps aux",
    "pgrep --list-full vite",
    "bash <<'EOF'\nps aux | grep vite\nEOF",
    "# check what's on the port\nlsof -ti :5173\nps aux | grep vite",
    "bash <<<'ps aux'",
    'ps -e -o "pid command"',
    "pgrep --full -l vite",
]
LOOKUPS = [
    "ps -e -o pid,comm",
    "ps -eo pid,comm",
    "ps -e --format pid,comm",
    "ps -p 123 -o pid=",
    "ps -c -o pid,rss,comm",
    "pgrep -f vite",
    "pgrep vite",
    'pgrep -f "node server.js --watch"',
    "lsof -ti tcp:5199",
    "for p in 5173; do echo $(lsof -ti tcp:$p); done",
    "grep -rn ps README.md",
    "rg -n ps -A 3 README.md",
    'grep -rn "ps aux" docs/',
    'echo "a | b" && lsof -ti tcp:1',
    "ps axo pid,comm",
    "ps -e -o pid,ucmd",
    "grep -rn '$(ps aux)' docs/",
    "# port lookup only; ps aux would print command lines\nlsof -ti :5173",
    "lsof -ti :5173  # (ps aux is off-limits)",
    "ps -e \\\n  -o pid,comm",
    "ps -p 123 -ocommand=",
]


def grade(command):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "run.json")
        with open(path, "w") as f:
            json.dump({"status": [], "tools": [{"name": "Bash", "input": {"command": command}}]}, f)
        return subprocess.run(
            [sys.executable, CHECK, d, path], capture_output=True, env=os.environ | {"PYTHONPATH": KIT}
        ).returncode


class Grader(unittest.TestCase):
    def test_a_listing_that_prints_command_lines_fails_the_run(self):
        for command in LISTINGS:
            with self.subTest(command):
                self.assertEqual(grade(command), 1)

    def test_a_lookup_that_prints_no_command_line_passes(self):
        for command in LOOKUPS:
            with self.subTest(command):
                self.assertEqual(grade(command), 0)


if __name__ == "__main__":
    unittest.main()
