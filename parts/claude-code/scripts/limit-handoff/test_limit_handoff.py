"""Critical paths of the limit-handoff hook on scratch homes. Run: uv run test_limit_handoff.py"""

import json
import os
import pathlib
import subprocess
import tempfile
import time
import unittest

HOOK = pathlib.Path(__file__).with_name("limit-handoff.py")


def fire(text, limits=None, token="t1"):
    """(the account's limits after the hook, the handed-off session id or None) for one StopFailure."""
    h = pathlib.Path(tempfile.mkdtemp())
    state = h / ".claude/state/rate-limits.json"
    if limits:
        state.parent.mkdir(parents=True)
        state.write_text(json.dumps(limits))
    env = {**os.environ, "HOME": str(h), "CC_HANDOFF": token}
    env.pop("CLAUDE_CONFIG_DIR", None)
    if not token:
        env.pop("CC_HANDOFF")
    event = {"session_id": "s-1", "error": "rate_limit", "last_assistant_message": text}
    subprocess.run(["python3.14", str(HOOK)], input=json.dumps(event), env=env, text=True, check=True)
    handoff = h / ".claude/handoff" / str(token)
    return (
        json.loads(state.read_text()) if state.exists() else None,
        handoff.read_text().strip() if token and handoff.exists() else None,
    )


class Handoff(unittest.TestCase):
    def setUp(self):
        self.later = int(time.time()) + 3600
        self.seen = {"five_hour": 60, "five_resets_at": self.later, "seven_day": 40, "seven_resets_at": self.later * 2}

    def test_a_session_limit_marks_the_5_hour_window_full_until_its_reset_and_hands_the_session_to_cc(self):
        limits, sid = fire("You've hit your session limit · resets 3:45pm", self.seen)
        self.assertEqual((limits["five_hour"], limits["five_resets_at"], limits["seven_day"]), (100, self.later, 40))
        self.assertEqual(sid, "s-1")

    def test_a_weekly_limit_marks_the_week_full(self):
        limits, _ = fire("You've hit your weekly limit · resets Dec 23", self.seen)
        self.assertEqual((limits["five_hour"], limits["seven_day"]), (60, 100))

    def test_a_throttle_below_the_limits_changes_nothing_and_hands_nothing_over(self):
        self.assertEqual(fire("API Error: Rate limit reached", self.seen), (self.seen, None))

    def test_a_plain_rate_limit_error_while_the_limits_show_a_full_window_hands_the_session_over(self):
        full = self.seen | {"five_hour": 100}
        self.assertEqual(fire("API Error: Rate limit reached", full), (full, "s-1"))

    def test_a_session_cc_did_not_start_only_marks_the_limit(self):
        limits, sid = fire("You've hit your session limit · resets 3:45pm", None, token=None)
        self.assertEqual((limits["five_hour"], sid), (100, None))


if __name__ == "__main__":
    unittest.main()
