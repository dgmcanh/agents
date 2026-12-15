"""Critical paths of claude-account on scratch homes. Run: uv run test_claude_account.py
LAUNCHER=<path> runs them against another copy, such as the old zsh one."""

import json
import os
import pathlib
import subprocess
import tempfile
import time
import unittest

LAUNCHER = pathlib.Path(os.environ.get("LAUNCHER", pathlib.Path(__file__).parent / "claude-account"))


def home():
    h = pathlib.Path(tempfile.mkdtemp()) / "home"
    for d in (".claude/sessions", ".claude-ab1/sessions", "bin"):
        (h / d).mkdir(parents=True)
    (h / ".claude-last-account").write_text("alteos\n")
    claude = h / "bin/claude"
    claude.write_text('#!/bin/sh\necho "${CLAUDE_CONFIG_DIR:-none} $*" > "$HOME/claude-args"\n')
    claude.chmod(0o755)
    return h


def run(h, *args):
    env = {**os.environ, "HOME": str(h), "PATH": f"{h / 'bin'}:{os.environ['PATH']}"}
    env.pop("CLAUDE_CONFIG_DIR", None)
    cmd = ["zsh", str(LAUNCHER)] if "zsh" in LAUNCHER.read_text().split("\n", 1)[0] else [str(LAUNCHER)]
    return subprocess.run([*cmd, *args], env=env, capture_output=True, text=True)


def limits(five, week, five_in=3600, week_in=86400):
    t = int(time.time())
    return json.dumps(
        {"five_hour": five, "five_resets_at": t + five_in, "seven_day": week, "seven_resets_at": t + week_in}
    )


class Linking(unittest.TestCase):
    def test_links_the_user_rules_so_the_other_account_loads_them(self):
        h = home()
        (h / ".claude/rules/handbook").mkdir(parents=True)
        run(h)
        self.assertTrue((h / ".claude-ab1/rules").is_symlink())

    def test_links_shared_entries_into_the_default_account_and_keeps_every_original(self):
        h = home()
        v = h / ".claude-ab1"
        (h / ".claude/sessions/1.json").write_text("old")
        (v / "sessions/1.json").write_text("dup")
        (v / "sessions/2.json").write_text("v")
        (v / "history.jsonl").write_text("hist")
        (h / ".claude/CLAUDE.md").write_text("mine")
        (v / "CLAUDE.md").write_text("theirs")
        run(h)
        self.assertTrue(all((v / e).is_symlink() for e in ("sessions", "history.jsonl", "CLAUDE.md")))
        got = [
            (h / ".claude" / f).read_text()
            for f in ("sessions/1.json", "sessions/2.json", "history.jsonl", "CLAUDE.md")
        ]
        self.assertEqual(got, ["old", "v", "hist", "mine"])
        backups = v / "shared-backups"
        self.assertEqual(next(backups.glob("CLAUDE.md.*")).read_text(), "theirs")
        self.assertEqual((next(backups.glob("sessions.*")) / "1.json").read_text(), "dup")

    def test_the_first_start_of_a_new_account_links_its_shared_entries(self):
        h = home()
        v = h / ".claude-ab1"
        (v / "sessions").rmdir()
        v.rmdir()
        (h / ".claude/settings.json").write_text("{}")
        run(h)
        self.assertTrue((v / "settings.json").is_symlink() and (v / "sessions").is_symlink())

    def test_a_live_session_of_the_account_defers_the_linking(self):
        h = home()
        v = h / ".claude-ab1"
        live = subprocess.Popen(["sleep", "300"])
        try:
            (v / f"sessions/{live.pid}.json").write_text("{}")
            (v / "projects/p").mkdir(parents=True)
            run(h)
            self.assertFalse((v / "sessions").is_symlink() or (v / "projects").is_symlink())
        finally:
            live.kill()
            live.wait()

    def test_a_fresh_lock_of_another_start_skips_the_linking_and_a_stale_one_is_cleared(self):
        h = home()
        v = h / ".claude-ab1"
        (v / ".link-lock").mkdir()
        (v / "projects").mkdir()
        run(h)
        self.assertFalse((v / "projects").is_symlink())
        os.utime(v / ".link-lock", (1577836800, 1577836800))
        (h / ".claude-last-account").write_text("alteos\n")
        run(h)
        self.assertTrue((v / "projects").is_symlink())
        self.assertFalse((v / ".link-lock").exists())

    def test_a_folder_that_clashes_with_a_file_still_links_and_starts_claude(self):
        h = home()
        v = h / ".claude-ab1"
        (v / "projects/x").mkdir(parents=True)
        (h / ".claude/projects").mkdir()
        (h / ".claude/projects/x").write_text("file")
        (v / "projects/y").mkdir()
        (v / "projects/y/s.jsonl").write_text("kept")
        r = run(h)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((v / "projects").is_symlink())
        self.assertTrue((h / "claude-args").exists())
        self.assertEqual((h / ".claude/projects/y/s.jsonl").read_text(), "kept")


class Turn(unittest.TestCase):
    def pick(self, alteos, ab1):
        h = home()
        for d, state in ((".claude", alteos), (".claude-ab1", ab1)):
            if state:
                (h / d / "state").mkdir()
                (h / d / "state/rate-limits.json").write_text(state)
        run(h)
        return (h / ".claude-last-account").read_text().strip()

    def test_skips_the_next_account_at_the_weekly_margin_and_counts_a_reset_window_as_free(self):
        got = [
            self.pick(limits(0, 10), limits(0, 94)),
            self.pick(limits(0, 10), limits(0, 95)),
            self.pick(limits(0, 10), limits(0, 98, 3600, -60)),
            self.pick(limits(0, 10), ""),
        ]
        self.assertEqual(got, ["ab1", "alteos", "ab1", "ab1"])

    def test_with_both_full_picks_the_one_with_more_sessions_left_or_the_one_that_frees_sooner(self):
        got = [
            self.pick(limits(85, 10), limits(0, 96)),
            self.pick(limits(0, 96), limits(80, 10)),
            self.pick(limits(100, 10, 600), limits(0, 100, 3600, 172800)),
        ]
        self.assertEqual(got, ["ab1", "alteos", "alteos"])

    def test_a_disabled_account_is_skipped_until_its_time_unless_named(self):
        h = home()
        until = time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() + 86400))
        run(h, "disable", "ab1", until)
        run(h)
        skipped = (h / ".claude-last-account").read_text().strip()
        run(h, "ab1", "-p", "hi")
        self.assertEqual((skipped, (h / "claude-args").read_text().strip()), ("alteos", f"{h}/.claude-ab1 -p hi"))

    def test_a_time_not_in_the_form_is_refused_and_writes_nothing(self):
        h = home()
        r = run(h, "disable", "ab1", "tomorrow 8pm")
        self.assertEqual((r.returncode, (h / ".claude-ab1/disabled-until").exists()), (2, False))


if __name__ == "__main__":
    unittest.main()
