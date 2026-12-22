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
    claude = h / "bin/claude"
    # STAY keeps the stand-in alive, as a real session is
    claude.write_text(
        '#!/bin/sh\necho "${CLAUDE_CONFIG_DIR:-none} $*" >> "$HOME/claude-args"\n[ -z "$STAY" ] || exec sleep "$STAY"\n'
    )
    claude.chmod(0o755)
    return h


def env(h, **extra):
    e = {**os.environ, "HOME": str(h), "PATH": f"{h / 'bin'}:{os.environ['PATH']}", **extra}
    e.pop("CLAUDE_CONFIG_DIR", None)
    return e


def run(h, *args):
    return subprocess.run([str(LAUNCHER), *args], env=env(h), capture_output=True, text=True)


def picked(h):
    """The account of each claude start, oldest first."""
    lines = (h / "claude-args").read_text().splitlines()
    return ["ab1" if line.startswith(f"{h}/.claude-ab1") else "alteos" for line in lines]


def limits(five, week, five_in=3600, week_in=86400):
    t = int(time.time())
    return json.dumps(
        {"five_hour": five, "five_resets_at": t + five_in, "seven_day": week, "seven_resets_at": t + week_in}
    )


def with_limits(alteos, ab1):
    h = home()
    for d, state in ((".claude", alteos), (".claude-ab1", ab1)):
        if state:
            (h / d / "state").mkdir()
            (h / d / "state/rate-limits.json").write_text(state)
    return h


def pick(alteos, ab1):
    h = with_limits(alteos, ab1)
    run(h)
    return picked(h)[-1]


class Linking(unittest.TestCase):
    def test_links_the_user_rules_so_the_other_account_loads_them(self):
        h = home()
        (h / ".claude/rules/handbook").mkdir(parents=True)
        run(h, "ab1")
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
        run(h, "ab1")
        self.assertTrue(all((v / e).is_symlink() for e in ("sessions", "history.jsonl", "CLAUDE.md")))
        got = [
            (h / ".claude" / f).read_text()
            for f in ("sessions/1.json", "sessions/2.json", "history.jsonl", "CLAUDE.md")
        ]
        self.assertEqual(got, ["old", "v", "hist", "mine"])
        backups = v / "shared-backups"
        self.assertEqual(next(backups.glob("CLAUDE.md.*")).read_text(), "theirs")
        self.assertEqual((next(backups.glob("sessions.*")) / "1.json").read_text(), "dup")

    def test_links_each_entry_a_part_in_the_store_shares_and_skips_a_broken_list(self):
        h = home()
        store = h / ".handbook/parts"
        (store / "sample").mkdir(parents=True)
        (store / "sample/account-shared.toml").write_text('shared = ["tally-modes", ".tally-active"]\n')
        (store / "broken").mkdir()
        (store / "broken/account-shared.toml").write_text("shared = [\n")
        (store / "odd").mkdir()
        (store / "odd/account-shared.toml").write_text("shared = [1]\n")
        (h / ".claude/tally-modes").mkdir()
        (h / ".claude/.tally-active").write_text("on")
        (h / ".claude/settings.json").write_text("{}")
        run(h, "ab1")
        v = h / ".claude-ab1"
        self.assertTrue(all((v / e).is_symlink() for e in ("tally-modes", ".tally-active", "settings.json")))

    def test_the_first_start_of_a_new_account_links_its_shared_entries(self):
        h = home()
        v = h / ".claude-ab1"
        (v / "sessions").rmdir()
        v.rmdir()
        (h / ".claude/settings.json").write_text("{}")
        run(h, "ab1")
        self.assertTrue((v / "settings.json").is_symlink() and (v / "sessions").is_symlink())

    def test_a_live_session_of_the_account_defers_the_linking(self):
        h = home()
        v = h / ".claude-ab1"
        live = subprocess.Popen(["sleep", "300"])
        try:
            (v / f"sessions/{live.pid}.json").write_text("{}")
            (v / "projects/p").mkdir(parents=True)
            run(h, "ab1")
            self.assertFalse((v / "sessions").is_symlink() or (v / "projects").is_symlink())
        finally:
            live.kill()
            live.wait()

    def test_a_fresh_lock_of_another_start_skips_the_linking_and_a_stale_one_is_cleared(self):
        h = home()
        v = h / ".claude-ab1"
        (v / ".link-lock").mkdir()
        (v / "projects").mkdir()
        run(h, "ab1")
        self.assertFalse((v / "projects").is_symlink())
        os.utime(v / ".link-lock", (1577836800, 1577836800))
        run(h, "ab1")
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
        r = run(h, "ab1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((v / "projects").is_symlink())
        self.assertTrue((h / "claude-args").exists())
        self.assertEqual((h / ".claude/projects/y/s.jsonl").read_text(), "kept")


class Pick(unittest.TestCase):
    def test_uses_first_the_account_whose_week_resets_first_however_little_it_has_left(self):
        got = [
            pick(limits(0, 50, week_in=86400), limits(0, 50, week_in=5 * 86400)),
            pick(limits(0, 50, week_in=5 * 86400), limits(0, 50, week_in=86400)),
            pick(limits(0, 93, week_in=28 * 3600), limits(0, 36, week_in=120 * 3600)),
        ]
        self.assertEqual(got, ["alteos", "ab1", "alteos"])

    def test_an_account_unseen_since_its_reset_goes_by_its_next_one(self):
        # it reset 5 days ago, so it resets again in 2
        self.assertEqual(pick(limits(0, 50, week_in=-5 * 86400), limits(0, 50, week_in=4 * 86400)), "alteos")

    def test_skips_an_account_with_no_room_for_one_more_session_in_its_5_hour_window(self):
        got = [
            pick(limits(77, 50, week_in=86400), limits(0, 50, week_in=5 * 86400)),
            pick(limits(78, 50, week_in=86400), limits(0, 50, week_in=5 * 86400)),
        ]
        self.assertEqual(got, ["alteos", "ab1"])

    def test_skips_an_account_at_the_weekly_margin_and_counts_a_reset_window_as_unused(self):
        got = [
            pick(limits(0, 94, week_in=3600), limits(0, 10, week_in=7 * 86400)),
            pick(limits(0, 95, week_in=3600), limits(0, 10, week_in=7 * 86400)),
            pick(limits(100, 98, -60, -60), limits(0, 10, week_in=7 * 86400)),
        ]
        self.assertEqual(got, ["alteos", "ab1", "alteos"])

    def test_a_burst_of_starts_spreads_over_both_5_hour_windows(self):
        h = with_limits(limits(34, 50, week_in=86400), limits(0, 50, week_in=5 * 86400))
        procs = []
        try:
            for n in range(1, 5):
                procs.append(subprocess.Popen([str(LAUNCHER)], env=env(h, STAY="30"), stderr=subprocess.DEVNULL))
                while not (h / "claude-args").exists() or len(picked(h)) < n:
                    time.sleep(0.05)
            self.assertEqual(picked(h), ["alteos", "alteos", "ab1", "ab1"])
        finally:
            for p in procs:
                p.kill()
                p.wait()

    def test_a_limits_file_that_is_not_an_object_counts_as_no_limits_seen(self):
        self.assertEqual(pick("[1]", limits(0, 95, week_in=5 * 86400)), "alteos")

    def test_a_session_that_ended_no_longer_holds_room(self):
        h = with_limits(limits(34, 50, week_in=86400), limits(0, 50, week_in=5 * 86400))
        for _ in range(3):
            run(h)
        self.assertEqual(picked(h), ["alteos", "alteos", "alteos"])

    def test_with_both_full_picks_the_one_with_more_sessions_left_or_the_one_that_frees_sooner(self):
        got = [
            pick(limits(85, 10), limits(0, 96)),
            pick(limits(0, 96), limits(80, 10)),
            pick(limits(100, 10, 600), limits(0, 100, 3600, 172800)),
        ]
        self.assertEqual(got, ["ab1", "alteos", "alteos"])

    def test_a_disabled_account_is_skipped_until_its_time_unless_named(self):
        h = home()
        until = time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() + 86400))
        run(h, "disable", "alteos", until)
        run(h)
        run(h, "alteos", "-p", "hi")
        self.assertEqual(picked(h), ["ab1", "alteos"])
        self.assertEqual((h / "claude-args").read_text().splitlines()[-1], "none -p hi")

    def test_a_time_not_in_the_form_is_refused_and_writes_nothing(self):
        h = home()
        r = run(h, "disable", "ab1", "tomorrow 8pm")
        self.assertEqual((r.returncode, (h / ".claude-ab1/disabled-until").exists()), (2, False))


if __name__ == "__main__":
    unittest.main()
