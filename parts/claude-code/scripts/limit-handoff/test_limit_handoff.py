"""Critical paths of a usage limit, end to end on scratch homes: cc starts the launcher, a stub claude fires the real
limit-handoff hook, and the test reads which account each start got. Run: uv run test_limit_handoff.py"""

import json
import os
import pathlib
import subprocess
import tempfile
import time
import unittest

HERE = pathlib.Path(__file__).parent
HOOK = HERE / "limit-handoff.py"
LAUNCHER = HERE.parent / "claude-account/claude-account"
CC = HERE.parent.parent / "shell/claude-code.zsh"
# the first start meets the limit: it fires the hook as Claude Code would, then waits WAIT seconds before it exits
CLAUDE = f"""#!/bin/sh
echo "${{CLAUDE_CONFIG_DIR:-alteos}} $*" >> "$HOME/calls"
if [ -n "$LIMIT_TEXT" ] && [ ! -f "$HOME/fired" ]; then
  touch "$HOME/fired"
  printf '{{"session_id":"s-1","error":"rate_limit","last_assistant_message":"%s"}}' "$LIMIT_TEXT" | python3.14 {HOOK}
  [ -z "$WAIT" ] || sleep "$WAIT"
fi
if [ -n "$REBIRTH" ] && [ ! -f "$HOME/fired" ]; then
  touch "$HOME/fired"
  mkdir -p "$HOME/.claude/handoff"
  printf '%s' "$REBIRTH" > "$HOME/.claude/handoff/$CC_HANDOFF"
fi
"""


def limits(five, week, five_in=3600, week_in=86400):
    t = int(time.time())
    return {"five_hour": five, "five_resets_at": t + five_in, "seven_day": week, "seven_resets_at": t + week_in}


class Limit(unittest.TestCase):
    def setUp(self):
        self.h = pathlib.Path(tempfile.mkdtemp())
        (self.h / "bin").mkdir()
        (self.h / "bin/claude").write_text(CLAUDE)
        (self.h / "bin/claude").chmod(0o755)
        # alteos's week resets first, so it is picked first
        self.state(".claude", limits(10, 50, week_in=86400))
        self.state(".claude-ab1", limits(10, 50, week_in=5 * 86400))

    def state(self, d, value):
        (self.h / d / "state").mkdir(parents=True, exist_ok=True)
        (self.h / d / "state/rate-limits.json").write_text(json.dumps(value))

    def env(self, text, **extra):
        e = {**os.environ, "HOME": str(self.h), "PATH": f"{self.h / 'bin'}:{os.environ['PATH']}", "LIMIT_TEXT": text}
        for k in ("CLAUDE_CONFIG_DIR", "CC_HANDOFF"):
            e.pop(k, None)
        return e | extra

    def cc(self, text, *args, **extra):
        """The account of each start a `cc` run made, then of one later start, after the status line rewrote alteos's
        limits to a quiet 10%."""
        script = f"source {CC}; CLAUDE_LAUNCHER={LAUNCHER}; cc {' '.join(args)}"
        subprocess.run(["zsh", "-fc", script], env=self.env(text, **extra), capture_output=True, timeout=30)
        return self.starts(), self.next_pick()

    def starts(self):
        lines = (self.h / "calls").read_text().splitlines()
        return [line.replace(f"{self.h}/.claude-ab1", "ab1").strip() for line in lines]

    def next_pick(self):
        self.state(".claude", limits(10, 50, week_in=86400))
        subprocess.run([str(LAUNCHER)], env=self.env(""), capture_output=True)
        return self.starts()[-1]

    def test_a_session_limit_resumes_the_session_on_the_other_account_and_keeps_the_limited_one_out(self):
        got = self.cc("You've hit your session limit · resets 3:45pm")
        self.assertEqual(got, (["alteos", "ab1 --resume s-1"], "ab1"))

    def test_a_model_limit_that_never_shows_in_the_limits_still_keeps_the_account_out(self):
        got = self.cc("You've hit your Opus limit · resets Dec 23")
        self.assertEqual(got, (["alteos", "ab1 --resume s-1"], "ab1"))

    def test_a_5_hour_limit_keeps_the_account_out_until_its_window_resets_not_for_the_week(self):
        limit = limits(100, 50)
        self.state(".claude", limit)
        event = json.dumps({"last_assistant_message": "You've hit your 5-hour limit · resets 1pm (Asia/Saigon)"})
        subprocess.run(["python3.14", str(HOOK)], input=event, env=self.env(""), text=True)
        self.assertEqual(int((self.h / ".claude/state/limit-until").read_text()), limit["five_resets_at"])

    def test_a_rebirth_resumes_on_the_account_it_names_or_the_launchers_pick_with_its_own_arguments(self):
        for account, want in (("ab1", "ab1"), ("", "alteos")):
            for f in ("fired", "calls"):
                (self.h / f).unlink(missing_ok=True)
            rebirth = f"s-1 {int(time.time()) + 60}\n{account}\n--model\nm-1\ncarry on now\n"
            starts = self.cc("", REBIRTH=rebirth)[0]
            self.assertEqual(starts, ["alteos", f"{want} --resume s-1 --model m-1 carry on now"])

    def test_a_throttle_below_the_limits_hands_nothing_over_and_blocks_nothing(self):
        self.assertEqual(self.cc("API Error: Rate limit reached"), (["alteos"], "alteos"))

    def test_a_plain_rate_limit_error_while_the_limits_show_a_full_window_hands_the_session_over(self):
        self.state(".claude", limits(100, 50, week_in=86400))
        got = self.cc("API Error: Rate limit reached", "alteos")
        self.assertEqual(got, (["alteos", "ab1 --resume s-1"], "ab1"))

    def test_a_session_that_exits_after_its_limit_reset_is_not_resumed(self):
        self.state(".claude", limits(10, 50, five_in=2, week_in=86400))
        self.assertEqual(self.cc("You've hit your session limit · resets 3:45pm", WAIT="3")[0], ["alteos"])

    def test_a_session_limit_after_a_model_limit_keeps_the_account_out_until_the_later_reset(self):
        self.state(".claude", limits(10, 50, five_in=2, week_in=86400))
        for text in ("You've hit your Opus limit · resets Dec 23", "You've hit your session limit · resets 3:45pm"):
            subprocess.run(
                ["python3.14", str(HOOK)],
                input=json.dumps({"last_assistant_message": text}),
                env=self.env(""),
                text=True,
            )
        time.sleep(3)
        self.assertEqual(self.next_pick(), "ab1")

    def test_an_event_that_is_not_an_object_changes_nothing(self):
        r = subprocess.run(["python3.14", str(HOOK)], input="[1]", env=self.env(""), capture_output=True, text=True)
        self.assertEqual((r.returncode, (self.h / ".claude/state/limit-until").exists()), (0, False))

    def test_a_session_cc_did_not_start_hands_nothing_over_but_keeps_the_limited_account_out(self):
        subprocess.run([str(LAUNCHER)], env=self.env("You've hit your session limit · resets 3:45pm"))
        self.assertEqual((list((self.h / ".claude").glob("handoff/*")), self.next_pick()), ([], "ab1"))


if __name__ == "__main__":
    unittest.main()
