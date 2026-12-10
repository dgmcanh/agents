"""Critical paths of the status line. Run: uv run test_statusline.py
STATUSLINE=<path> runs them against another copy, such as the old bash one."""

import json
import os
import pathlib
import re
import subprocess
import tempfile
import time
import unittest

SCRIPT = pathlib.Path(os.environ.get("STATUSLINE", pathlib.Path(__file__).parent / "statusline.py"))


def render(payload, config_dir):
    cmd = ["bash", str(SCRIPT)] if SCRIPT.suffix == ".sh" else ["python3.14", str(SCRIPT)]
    env = {**os.environ, "CLAUDE_CONFIG_DIR": str(config_dir)}
    r = subprocess.run(cmd, input=json.dumps(payload), env=env, capture_output=True, text=True)
    return re.sub(r"\x1b\[[0-9;]*m", "", r.stdout)


class StatusLine(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp())
        self.now = int(time.time())

    def test_records_the_last_seen_limits_for_the_account_picker(self):
        limits = {
            "five_hour": {"used_percentage": 42.5, "resets_at": self.now + 3600},
            "seven_day": {"used_percentage": 96, "resets_at": self.now + 86400},
        }
        render({"model": {"display_name": "Opus"}, "rate_limits": limits}, self.dir)
        saved = json.loads((self.dir / "state/rate-limits.json").read_text())
        self.assertEqual(
            {k: saved[k] for k in ("five_hour", "five_resets_at", "seven_day", "seven_resets_at")},
            {
                "five_hour": 42.5,
                "five_resets_at": self.now + 3600,
                "seven_day": 96,
                "seven_resets_at": self.now + 86400,
            },
        )
        self.assertLessEqual(abs(saved["at"] - self.now), 5)

    def test_writes_no_limits_before_the_first_answer_and_still_shows_the_context_left(self):
        window = {"used_percentage": 20, "context_window_size": 200000, "total_input_tokens": 40000}
        out = render({"model": {"display_name": "Opus"}, "context_window": window}, self.dir)
        self.assertFalse((self.dir / "state/rate-limits.json").exists())
        self.assertIn("(160k left)", out)

    def test_percent_and_tokens_left_measure_the_same_full_window(self):
        window = {"used_percentage": 41, "context_window_size": 1000000, "total_input_tokens": 164000}
        out = render({"model": {"display_name": "Opus"}, "context_window": window}, self.dir)
        self.assertIn("16% (836k left)", out)


if __name__ == "__main__":
    unittest.main()
