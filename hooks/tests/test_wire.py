"""Critical paths of wire on temp workspaces holding an older wiring. Run: uv run hooks/tests/test_wire.py"""

import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

A = pathlib.Path(__file__).resolve().parents[2]
V = (A / ".python-version").read_text().strip()
OLD = 'python3 "$CLAUDE_PROJECT_DIR/../agents/hooks/'
OLD_SETTINGS = {
    "hooks": {
        "SessionStart": [
            {
                "hooks": [
                    {"type": "command", "command": f'{OLD}load-rules.py" 1'},
                    {"type": "command", "command": "echo hi"},
                    {"type": "prompt", "prompt": "check it"},
                    {
                        "type": "command",
                        "command": '[ ! -f "$CLAUDE_PROJECT_DIR/../agents/skills/tauri-builds/scripts/cap-targets.sh" ] || sh "$CLAUDE_PROJECT_DIR/../agents/skills/tauri-builds/scripts/cap-targets.sh" "$CLAUDE_PROJECT_DIR"',
                        "async": True,
                        "timeout": 600,
                    },
                ]
            }
        ],
        "Stop": [{"hooks": [{"type": "command", "command": f'{OLD}confidence-gate.py"'}]}],
        "PreToolUse": [
            {"matcher": ".*transitionJiraIssue", "hooks": [{"type": "command", "command": f'{OLD}dod-gate.py"'}]},
            {
                "matcher": "Edit|MultiEdit|Write|Read",
                "hooks": [
                    {"type": "command", "command": f'{OLD}comment-length.py"'},
                    {"type": "command", "command": f'{OLD}no-attribution.py"'},
                    {
                        "type": "command",
                        "command": f'[ ! -f "$CLAUDE_PROJECT_DIR/../agents/hooks/git-guard.py" ] || {OLD}git-guard.py"',
                    },
                    {"type": "command", "command": 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/own.py"'},
                ],
            },
        ],
    }
}


def wire(agents, ws):
    return subprocess.run(["uv", "run", "-q", str(agents / "wire.py"), str(ws)], capture_output=True, text=True)


class Wire(unittest.TestCase):
    def setUp(self):
        self.t = pathlib.Path(tempfile.mkdtemp())
        self.agents = self.t / "agents"
        (self.agents / "hooks").mkdir(parents=True)
        for f in (".python-version", "ruff.toml", "wire.py"):
            shutil.copy(A / f, self.agents / f)
        self.ws = self.t / "ws"
        (self.ws / ".claude").mkdir(parents=True)
        self.settings = self.ws / ".claude/settings.json"
        self.settings.write_text(json.dumps(OLD_SETTINGS))
        (self.ws / "CLAUDE.md").write_text("# CLAUDE.md\n@../agents/rules.md\n")

    def hooks(self):
        d = json.loads(self.settings.read_text())
        return [h for e in d["hooks"].values() for g in e for h in g["hooks"]]

    def test_moves_an_older_wiring_to_guarded_pinned_hooks_and_drops_the_retired_ones(self):
        self.assertEqual(wire(self.agents, self.ws).returncode, 0)
        cmds = [h["command"] for h in self.hooks() if "command" in h]
        shared = [c for c in cmds if "agents/hooks/" in c]
        rx = (
            r'\[ ! -f "\$CLAUDE_PROJECT_DIR/\.\./agents/hooks/([\w-]+\.py)" \] \|\| python'
            + re.escape(V)
            + r' "\$CLAUDE_PROJECT_DIR/\.\./agents/hooks/\1"'
        )
        self.assertTrue(shared and all(re.fullmatch(rx, c) for c in shared), shared)
        self.assertEqual(sum("git-guard.py" in c for c in cmds), 1)
        self.assertFalse([c for c in cmds if re.search("load-rules|confidence-gate|no-attribution", c)])
        self.assertIn(f'python{V} "$CLAUDE_PROJECT_DIR/.claude/hooks/own.py"', cmds)
        self.assertIn("echo hi", cmds)
        self.assertIn({"type": "prompt", "prompt": "check it"}, self.hooks())

    def test_runs_the_python_target_cap_at_session_start_in_place_of_the_shell_one(self):
        wire(self.agents, self.ws)
        caps = [h for h in self.hooks() if "tauri-builds/scripts/cap-targets" in h.get("command", "")]
        cap = '"$CLAUDE_PROJECT_DIR/../agents/skills/tauri-builds/scripts/cap-targets.py"'
        self.assertEqual(
            caps,
            [
                {
                    "type": "command",
                    "command": f'[ ! -f {cap} ] || python{V} {cap} "$CLAUDE_PROJECT_DIR"',
                    "async": True,
                    "timeout": 600,
                }
            ],
        )

    def test_a_hook_whose_script_is_missing_exits_0_and_a_present_one_keeps_its_exit_code(self):
        wire(self.agents, self.ws)
        cmd = next(h["command"] for h in self.hooks() if "comment-length" in h.get("command", ""))
        missing = subprocess.run(
            ["sh", "-c", cmd],
            env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.t / "nowhere/ws")},
            stdin=subprocess.DEVNULL,
        )
        (self.agents / "hooks/comment-length.py").write_text("import sys\nsys.exit(2)\n")
        present = subprocess.run(
            ["sh", "-c", cmd], env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.ws)}, stdin=subprocess.DEVNULL
        )
        self.assertEqual([missing.returncode, present.returncode], [0, 2])

    def test_a_second_run_changes_nothing(self):
        wire(self.agents, self.ws)
        before = self.settings.read_text()
        wire(self.agents, self.ws)
        self.assertEqual(self.settings.read_text(), before)

    def test_keeps_a_pin_file_the_workspace_owns(self):
        (self.ws / ".python-version").write_text("3.12\n")
        out = wire(self.agents, self.ws).stdout
        self.assertEqual(
            ((self.ws / ".python-version").is_symlink(), (self.ws / ".python-version").read_text()), (False, "3.12\n")
        )
        self.assertIn("skip .python-version", out)

    def test_a_pin_uv_cannot_install_stops_before_any_change(self):
        (self.agents / ".python-version").write_text("3.99\n")
        before = self.settings.read_text()
        r = wire(self.agents, self.ws)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.settings.read_text(), before)

    def test_a_pin_with_no_python_command_on_path_stops_before_any_change(self):
        patch = subprocess.run(
            [f"python{V}", "-c", "import platform; print(platform.python_version())"], capture_output=True, text=True
        )
        (self.agents / ".python-version").write_text(patch.stdout)
        before = self.settings.read_text()
        r = wire(self.agents, self.ws)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.settings.read_text(), before)


if __name__ == "__main__":
    unittest.main()
