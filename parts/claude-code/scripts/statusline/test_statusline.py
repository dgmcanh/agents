"""Critical paths of the status line. Run: uv run test_statusline.py
STATUSLINE=<path> runs the rendered cases against another copy, such as the old bash one."""

import json
import os
import pathlib
import re
import subprocess
import tempfile
import time
import unittest
from unittest import mock

import statusline

SCRIPT = pathlib.Path(os.environ.get("STATUSLINE", pathlib.Path(__file__).parent / "statusline.py"))
DAY = 86400
# 2027-03-01, with no offer near it
NOW = 1803859200


def render(payload, config_dir):
    cmd = ["bash", str(SCRIPT)] if SCRIPT.suffix == ".sh" else ["python3.14", str(SCRIPT)]
    # a scratch HOME, so the forecast never counts the real accounts
    env = {**os.environ, "CLAUDE_CONFIG_DIR": str(config_dir), "HOME": str(config_dir.parent)}
    r = subprocess.run(cmd, input=json.dumps(payload), env=env, capture_output=True, text=True)
    return re.sub(r"\x1b\[[0-9;]*m", "", r.stdout)


class StatusLine(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp()) / ".claude-ab1"
        self.dir.mkdir()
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

    def test_an_idle_session_shows_and_keeps_the_newer_limits_another_session_saved(self):
        def session(five, week):
            limits = {"five_hour": {"used_percentage": five, "resets_at": self.now + 3600}}
            limits["seven_day"] = {"used_percentage": week, "resets_at": self.now + DAY}
            return render({"rate_limits": limits}, self.dir)

        session(40, 76)
        self.assertIn("76%", session(20, 74))
        session(20, 76)
        saved = json.loads((self.dir / "state/rate-limits.json").read_text())
        self.assertEqual((saved["five_hour"], saved["seven_day"]), (40, 76))

    def test_signing_in_to_another_account_starts_from_its_own_limits(self):
        def signed_in(account, used, days_left):
            (self.dir / ".claude.json").write_text(json.dumps({"oauthAccount": {"accountUuid": account}}))
            week = {"used_percentage": used, "resets_at": self.now + days_left * DAY}
            five = {"used_percentage": 1, "resets_at": self.now + 3600}
            return render({"rate_limits": {"five_hour": five, "seven_day": week}}, self.dir)

        signed_in("one", 90, 6)
        self.assertIn(" 5%", signed_in("two", 5, 2))
        self.assertEqual(json.loads((self.dir / "state/rate-limits.json").read_text())["seven_day"], 5)

    def test_a_malformed_limits_file_never_blanks_the_status_line(self):
        for bad in ('{"seven_day": 5, "seven_resets_at": "soon"}', '{"seven_day": "5"}', "[]", "{"):
            with self.subTest(bad):
                (self.dir / "state").mkdir(exist_ok=True)
                (self.dir / "state/rate-limits.json").write_text(bad)
                week = {"used_percentage": 12, "resets_at": self.now + DAY}
                self.assertIn("12%", render({"rate_limits": {"seven_day": week}}, self.dir))


class Forecast(unittest.TestCase):
    """Each case gives (percent at this account's reset, days until every account is empty or None)."""

    def setUp(self):
        self.home = pathlib.Path(tempfile.mkdtemp())
        self.enterContext(mock.patch.dict(os.environ, HOME=str(self.home)))
        self.saved = {}

    def see(self, used, days_left, at=0, window=0):
        """This account's answer `at` days from NOW, in the numbered 5-hour window."""
        five = {"used_percentage": 1, "resets_at": NOW + window * 18000}
        week = {"used_percentage": used, "resets_at": NOW + days_left * DAY}
        self.saved = statusline.remember(self.saved, five, week, NOW + at * DAY)

    def other_account(self, used, days_left):
        (self.home / ".claude/state").mkdir(parents=True)
        record = {"seven_day": used, "seven_resets_at": NOW + days_left * DAY}
        (self.home / ".claude/state/rate-limits.json").write_text(json.dumps(record))

    def assertForecast(self, percent, empty_in, at=0):
        now = NOW + at * DAY
        got, empty = statusline.forecast(self.home / ".claude-ab1", self.saved, now)
        self.assertAlmostEqual(got, percent, places=3)
        if empty_in is None:
            self.assertIsNone(empty)
        else:
            self.assertIsNotNone(empty)
            self.assertAlmostEqual((empty - now) / DAY, empty_in, places=3)

    def offer(self, start, end):
        spans = ((NOW + start * DAY, NOW + end * DAY),)
        self.enterContext(mock.patch.object(statusline, "HALF_RATE", spans))

    def test_a_pace_that_lasts_to_the_reset(self):
        self.see(40, 3.5)
        self.assertForecast(80, None)

    def test_a_pace_too_high_names_when_the_account_is_empty(self):
        # 20% a day, 30% left
        self.see(70, 3.5)
        self.assertForecast(140, 1.5)

    def test_an_account_that_runs_out_is_carried_by_the_other_one(self):
        self.see(70, 3.5)
        self.other_account(10, 3.5)
        self.assertForecast(140, None)

    def test_accounts_that_run_out_together_name_when_the_last_one_is_empty(self):
        # 40% a day in all, 60% left between them
        self.see(70, 3.5)
        self.other_account(70, 3.5)
        self.assertForecast(140, 1.5)

    def test_the_account_that_resets_first_is_full_again_for_the_rest_of_the_forecast(self):
        # 32% a day: 60% left covers the first day, and the refill the next two
        self.see(84, 1)
        self.other_account(72, 3)
        self.assertForecast(98, None)

    def test_a_disabled_account_carries_nothing(self):
        self.see(70, 3.5)
        self.other_account(10, 3.5)
        (self.home / ".claude/disabled-until").write_text(f"{NOW + DAY}\n")
        self.assertForecast(140, 1.5)

    def test_another_account_past_its_reset_is_full_and_keeps_last_weeks_pace(self):
        # it reset a day ago: 100% left, at 6/7 of last week's 70%
        self.see(70, 3.5)
        self.other_account(70, -1)
        got = statusline.account_week(statusline.load(self.home / ".claude"), NOW)
        self.assertEqual(got[:2], (NOW + 6 * DAY, 100))
        self.assertAlmostEqual(got[2], 60 / 7)

    def test_the_week_before_steadies_the_pace_after_a_reset(self):
        # 40% on day one and 6/7 of last week's 70% make 100% in 7 days
        self.see(70, -1, at=-1.1)
        self.see(40, 6)
        self.assertForecast(40 + 6 * 100 / 7, 4.2)

    def test_a_session_still_holding_last_weeks_limits_changes_nothing(self):
        self.see(5, 6)
        now = self.saved
        self.see(90, -1)
        self.assertIs(self.saved, now)

    def test_a_reset_of_the_limits_midweek_keeps_the_pace(self):
        # 70% over 3.5 days, then cleared with the reset time unchanged
        self.see(70, 3.5)
        self.see(0, 3.5)
        self.assertForecast(70, None)

    def test_a_session_from_before_a_reset_of_the_limits_changes_nothing(self):
        self.see(70, 3.5)
        self.see(0, 3.5)
        self.see(70, 3.5)
        self.see(1, 3.5)
        # 71% in 3.5 days, with 1% on the meter
        self.assertForecast(72, None)

    def test_a_session_idle_since_an_earlier_5_hour_window_changes_nothing(self):
        self.see(70, 3.5, window=1)
        self.see(0, 3.5, window=2)
        now = self.saved
        self.see(70, 3.5, window=1)
        self.assertIs(self.saved, now)

    def test_a_session_whose_5_hour_window_has_passed_never_lowers_the_weekly_use(self):
        self.see(76, 3.5)
        week = {"used_percentage": 40, "resets_at": NOW + 3.5 * DAY}
        self.assertIs(statusline.remember(self.saved, {}, week, NOW), self.saved)

    def test_a_session_from_before_a_reset_without_a_5_hour_window_changes_nothing(self):
        self.see(70, 3.5)
        self.see(1, 3.5)
        week = {"used_percentage": 70, "resets_at": NOW + 3.5 * DAY}
        self.assertIs(statusline.remember(self.saved, {}, week, NOW), self.saved)

    def test_an_earlier_reset_still_to_come_is_another_accounts_week(self):
        # saved by an idle session of the account that was signed in before
        self.see(90, 6)
        self.see(6, 2)
        self.assertEqual((self.saved["seven_day"], self.saved["seven_day_before"]), (6, None))

    def test_a_week_nobody_saw_never_counts_as_a_week_without_use(self):
        # 20% on day one after two weeks away is 20% a day
        self.see(50, -8, at=-9)
        self.see(20, 6)
        self.assertForecast(140, 4)

    def test_accounts_that_reset_at_the_same_moment_are_both_full_again(self):
        # 42% a day in all, 150% left; both refills make 266% for the last two days
        weeks = [(NOW + DAY, 50, 14), (NOW + DAY, 50, 14), (NOW + 3 * DAY, 50, 14)]
        self.assertIsNone(statusline.empty_at(weeks, NOW))

    def test_an_offer_halves_what_the_rest_of_the_week_costs(self):
        # 20% a day before it, 10% a day from now on
        self.offer(0, 7)
        self.see(70, 3.5)
        self.assertForecast(105, 3)

    def test_use_during_an_offer_counts_double_once_it_ends(self):
        # 35% at half rate is 20% a day at the full one
        self.offer(-3.5, 0)
        self.see(35, 3.5)
        self.assertForecast(105, 3.25)

    def test_an_offer_that_ends_before_the_reset_costs_half_until_then(self):
        # 20% a day: 10% in the last day of the offer, then the last 20% in one more day
        self.offer(0, 1)
        self.see(70, 3.5)
        self.assertForecast(130, 2)

    def test_last_weeks_use_under_an_offer_counts_double_this_week(self):
        # 35% of a half-rate week is 10% a day, the pace right at the reset
        self.offer(-7, 0)
        self.see(35, 0, at=-0.1)
        self.assertForecast(70, None)


class Offers(unittest.TestCase):
    """The tags of this account's announced offers, during the offer of December 2026 unless a case says otherwise."""

    DURING = 1797900000

    def tags(self, notice=statusline.OFFER_NOTICE, grant=statusline.RESET_GRANT, record=None, now=DURING):
        flags = {"tengu_rate_limit_promo_notices": [{"bar": "seven_day", "text": notice}] if notice else []}
        flags["tengu_goofy_hippo"] = {"grantId": grant} if grant else {}
        return statusline.offers({"cachedFeatureFlags": flags}, record or {}, now)

    def test_an_offer_with_its_limit_reset_unused(self):
        self.assertEqual(self.tags(), ["2x", "free reset"])

    def test_an_account_without_the_notice_has_no_offer(self):
        self.assertEqual(self.tags(notice=None, grant=None), [])

    def test_a_limit_reset_seen_during_the_offer_is_used_even_in_a_later_week(self):
        five, day = {"used_percentage": 1, "resets_at": self.DURING + 3600}, self.DURING + DAY
        record = statusline.remember({}, five, {"used_percentage": 70, "resets_at": day}, self.DURING)
        record = statusline.remember(record, five, {"used_percentage": 0, "resets_at": day}, self.DURING)
        record = statusline.remember(record, five, {"used_percentage": 1, "resets_at": day + 7 * DAY}, day + 60)
        self.assertEqual(self.tags(record=record, now=day + 60), ["2x"])

    def test_the_limit_reset_lapses_before_the_offer_ends(self):
        # 2026-12-24 23:59 PT, then 2027-01-03 16:00 PT
        self.assertEqual(self.tags(now=1798185539), ["2x", "free reset"])
        self.assertEqual(self.tags(now=1798185540), ["2x"])
        self.assertEqual(self.tags(now=1799020799), ["2x"])
        self.assertEqual(self.tags(now=1799020800), [])

    def test_an_unknown_notice_or_reset_is_a_new_offer(self):
        self.assertEqual(self.tags(notice="3x usage in March", grant=None), ["new offer"])
        self.assertEqual(self.tags(notice=None, grant="full-reset-2703"), ["new offer"])

    def test_a_changed_or_missing_store_gives_no_tag_and_no_crash(self):
        for flags in (None, [], "x", {"tengu_rate_limit_promo_notices": "x", "tengu_goofy_hippo": [1]}):
            with self.subTest(flags):
                self.assertEqual(statusline.offers({"cachedFeatureFlags": flags}, {}, self.DURING), [])
        for value in (None, "", 5, [], ["a"], {"en": "a"}):
            with self.subTest(value):
                odd = {"tengu_rate_limit_promo_notices": [None, {}, {"text": value}]}
                odd["tengu_goofy_hippo"] = {"grantId": value}
                self.assertEqual(statusline.offers({"cachedFeatureFlags": odd}, {}, self.DURING), [])


if __name__ == "__main__":
    unittest.main()
