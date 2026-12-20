# /// script
# requires-python = ">=3.14"
# ///
"""Drives look.js in a headless page over the fixtures: each probe kind the agent relies on is found on a dirty fixture."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(os.environ.get("LOOK_DIR", Path(__file__).parent)).resolve()
LOOK = (HERE / "look.js").read_text()
SESSION = f"lookcheck-{os.getpid()}"
TMP = Path(tempfile.mkdtemp(prefix="test-look-"))


def A(*args: str) -> str:
    r = subprocess.run(["agent-browser", "--session", SESSION, *args], capture_output=True, text=True, timeout=120)
    return r.stdout.strip()


def ev(js: str):
    v = json.loads(A("eval", js))
    return json.loads(v) if isinstance(v, str) else v


def load(fixture: str) -> None:
    A("open", f"file://{HERE}/fixtures/{fixture}")
    A("eval", LOOK)


def cell(name: str, fixture: str, *extra: str) -> dict:
    port = re.search(r"127\.0\.0\.1:(\d+)", A("get", "cdp-url")).group(1)
    subprocess.run(
        ["node", str(HERE / "cell.mjs"), port, f"file://{HERE}/fixtures/{fixture}", str(TMP / "cells"), name, *extra],
        capture_output=True,
        text=True,
        timeout=120,
    )
    return json.loads((TMP / "cells" / f"{name}.json").read_text())


def snaps(d: dict) -> set[str]:
    return {f["where"] for f in d["motion"] if f["kind"] == "snap"}


class Look(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global SESSION
        out = subprocess.run(
            ["agent-browser", "session", "id", "--scope", "worktree", "--prefix", SESSION],
            capture_output=True,
            text=True,
        ).stdout.strip()
        SESSION = out or SESSION

    @classmethod
    def tearDownClass(cls):
        A("close")
        shutil.rmtree(TMP, ignore_errors=True)

    def setUp(self):
        A("set", "viewport", "800", "600", "1")
        A("set", "media", "light")

    def test_rest_probe_finds_each_kind_on_the_dirty_page(self):
        load("dirty.html")
        found = {(f["kind"], f["where"]) for f in ev("JSON.stringify(look({ coarse: true }))")["findings"]}
        want = [
            ("page-overflow", "html"), ("clipped", "#clip"), ("uneven-gaps", "#gaps"), ("uneven-sizes", "#sizes"),
            ("misaligned-edges", "#edges"), ("off-centre", "#centre"), ("radius-nesting", "#nest > div:nth-child(1)"),
            ("tap-target", "#small"), ("wrapped", "#wrap"), ("lowercase-label", "#lower"), ("all-caps", "#caps"),
            ("covered-tabbable", "#under"), ("boundary-contrast", "#faint"),
            ("tap-target", "#crowd > button:nth-child(1)"),
        ]  # fmt: skip
        for pair in want:
            with self.subTest(pair=pair):
                self.assertIn(pair, found)

    def test_a_fixed_box_past_the_window_edge_is_found(self):
        load("offscreen.html")
        d = ev("JSON.stringify(look({ coarse: false }))")
        self.assertEqual([(f["kind"], f["where"]) for f in d["findings"]], [("offscreen", "#past")])

    def test_a_toast_over_a_control_is_found_whole_or_in_part_and_nothing_else_is(self):
        load("data.html")
        got = {
            f["where"]: f["severity"]
            for f in ev("JSON.stringify(look({ coarse: false }))")["findings"]
            if f["kind"] == "covered-control"
        }
        self.assertEqual(got, {"#under": "broken", "#pill": "broken", "#half": "bad"})

    def test_stress_keeps_the_spaces_between_words_and_refuses_an_unknown_kind(self):
        load("data.html")
        ev("look.stress('long')")
        self.assertEqual(json.loads(A("eval", "document.getElementById('spaced').textContent")).count("  "), 0)
        self.assertNotIn("soontoday", json.loads(A("eval", "document.getElementById('spaced').textContent")))
        for kind in ("toString", "constructor", "nope"):
            with self.subTest(kind=kind):
                threw = A(
                    "eval",
                    f"(() => {{ try {{ look.stress('{kind}'); return 'no throw' }} catch {{ return 'threw' }} }})()",
                )
                self.assertEqual(json.loads(threw), "threw")

    def test_generated_data_breaks_a_box_that_cannot_shrink_and_spares_one_that_can(self):
        def boxes() -> set[str]:
            found = ev("JSON.stringify(look({ coarse: false }))")["findings"]
            return {f["where"].split(" ")[0] for f in found if f["where"].endswith("-box") or "-box " in f["where"]}

        load("data.html")
        self.assertEqual(boxes(), set())
        for kind in ("unbroken", "long", "intl"):
            with self.subTest(kind=kind):
                load("data.html")
                self.assertGreater(ev(f"look.stress('{kind}')"), 0)
                self.assertEqual(json.loads(A("eval", "document.getElementById('amount').textContent")), "€1.200,00")
                got = boxes()
                self.assertNotIn("#tight-box", got)
                if kind == "unbroken":
                    self.assertIn("#loose-box", got)

    def test_a_target_behind_an_open_modal_is_not_judged(self):
        load("data.html")
        where = lambda: {f["where"] for f in ev("JSON.stringify(look({ coarse: false }))")["findings"]}  # noqa: E731
        self.assertIn("#behind-a", where())
        A("eval", "document.getElementById('modal').showModal(); 'ok'")
        self.assertFalse({"#behind-a", "#behind-b"} & where())

    def test_a_box_that_cuts_off_a_grandchild_is_found_clipped(self):
        load("data.html")
        ev("look.stress('unbroken')")
        found = {(f["kind"], f["where"]) for f in ev("JSON.stringify(look({ coarse: false }))")["findings"]}
        self.assertIn(("clipped", "#loose-box"), found)

    def test_composition_kinds_are_found_and_no_c_row_fires(self):
        load("compose.html")
        kinds = ("mixed-controls", "notch", "cramped", "joined-end", "joined-strength", "card-in-card", "edge-bar")
        kinds += ("padding-asymmetry", "uneven-heights", "sibling-drift", "scrollbar-inset")
        found = ev("JSON.stringify(look({ coarse: false }))")["findings"]
        self.assertEqual({f["kind"] for f in found if f["kind"] in kinds}, set(kinds))
        self.assertFalse([f["where"] for f in found if "#c-" in f["where"]])
        rows = {("card-in-card", "#d-incard"), ("edge-bar", "#d-edgebar"), ("padding-asymmetry", "#d-pad")}
        rows |= {("uneven-heights", "#d-heights"), ("sibling-drift", "#d-drift"), ("sibling-drift", "#d-edgedrift")}
        rows |= {("scrollbar-inset", "#d-scroll"), ("edge-bar", "#d-onebar")}
        new = {kind for kind, _ in rows}
        self.assertEqual({(f["kind"], f["where"].split(" ")[0]) for f in found if f["kind"] in new}, rows)

    def test_diff_names_a_change_with_no_transition_and_spares_a_transitioned_one(self):
        load("dirty.html")
        d = ev(
            "look.capture('off'); for (const id of ['flip', 'ok', 'menu', 'round', 'shove']) document.getElementById(id).classList.add('on'); look.capture('on'); JSON.stringify(look.diff('off', 'on'))"
        )
        flip = [f for f in d if f["where"] == "#flip"]
        self.assertTrue(flip and "background-color" in flip[0]["missing"] and "translate" in flip[0]["missing"])
        self.assertFalse(any(f["where"] == "#ok" for f in d))
        self.assertTrue(any(f["where"] == "#menu" and "display" in f["discrete"] for f in d))
        self.assertTrue(any(f["where"] == "#shove" and "margin-left" in f["missing"] for f in d))

    def test_diff_still_flags_a_jump_made_after_a_view_transition_ended(self):
        load("motion.html")
        A("eval", "look.watch(600)")
        A("eval", "swap(); 'ok'")
        time.sleep(0.8)
        A("eval", "look.motion(); look.capture('a'); 'ok'")
        A("eval", "document.getElementById('glide').style.marginLeft = '30px'; 'ok'")
        d = ev("look.capture('b'); JSON.stringify(look.diff('a', 'b'))")
        self.assertTrue(
            any(f["kind"] == "no-transition" and f["where"] == "#glide" and f["severity"] == "bad" for f in d)
        )

    def test_a_border_stronger_in_dark_is_found_whichever_capture_comes_first(self):
        load("border.html")
        A("eval", "look.capture('light')")
        A("set", "media", "dark")
        A("eval", "look.capture('dark')")
        for a, b in (("light", "dark"), ("dark", "light")):
            d = ev(f"JSON.stringify(look.diff('{a}', '{b}'))")
            self.assertEqual([f["where"] for f in d if f["kind"] == "border-contrast"], ["#hard"], (a, b))

    def test_a_running_view_transition_is_finished_before_the_read(self):
        load("motion.html")
        n = A(
            "eval",
            "(async () => { const t = swap(); await t.ready; look(); return document.getAnimations().filter((a) => a.playState === 'running' && a.effect?.pseudoElement?.startsWith('::view-transition')).length })()",
        )
        self.assertEqual(n, "0")

    def test_a_crop_at_device_scale_3_lands_inside_the_frame(self):
        load("motion.html")
        A("set", "viewport", "400", "600", "3")
        port = re.search(r"127\.0\.0\.1:(\d+)", A("get", "cdp-url")).group(1)
        out = TMP / "dpr"
        subprocess.run(
            ["node", str(HERE / "frames.mjs"), port, "motion.html", str(out), "dirty()", "600", "--crop", "#now"],
            capture_output=True,
            timeout=120,
        )
        d = json.loads((out / "frames.json").read_text())
        width = int.from_bytes((out / d["frames"][-1]["file"]).read_bytes()[16:20], "big")
        x, _, cw, _ = d["crop"]
        self.assertTrue(x + cw <= width and 100 <= cw <= width)

    def test_the_probe_waits_for_a_late_page(self):
        d = cell("late", "late.html", "--w", "800", "--h", "600")
        self.assertTrue(any(f["kind"] == "tap-target" and f["where"] == "#late" for f in d["rest"]["findings"]))

    def test_a_reduced_motion_setting_left_in_the_session_does_not_reach_a_cell(self):
        A("open", "about:blank")
        A("set", "media", "light", "reduced-motion")
        try:
            d = cell("leak", "motion.html", "--w", "900", "--h", "600")
        finally:
            A("set", "media", "light")
        self.assertIs(d["env"].get("reduced"), False)

    def test_motion_names_a_snap_a_vanish_an_opaque_arrival_and_a_drifting_list(self):
        A("open", "about:blank")
        d = cell("motion-dirty", "motion.html", "--w", "900", "--h", "600", "--open", "dirty()")
        got = {(f["kind"], f["where"]) for f in d["motion"]}
        want = {
            ("snap", "#snap"),
            ("snap", "#now"),
            ("pop", "#gone"),
            ("pop", "#arrive"),
            ("anchor-drift", "#pop-menu"),
        }
        self.assertLessEqual(want, got)

    def test_a_scroll_does_not_hide_a_snap(self):
        A("open", "about:blank")
        for name, fn, want in (
            ("pinned", "pinned()", {"#pin"}),
            ("glided", "glided()", {"#jump"}),
            ("hopped", "hopped()", {"#pane-hop", "#pane-pop"}),
        ):
            with self.subTest(name=name):
                d = cell(f"motion-{name}", "motion.html", "--w", "900", "--h", "600", "--open", fn)
                self.assertEqual(snaps(d), want)

    def test_a_change_right_after_watch_is_judged_and_a_missing_watch_root_throws(self):
        load("motion.html")
        A("eval", "look.watch(600)")
        A("eval", "document.getElementById('gone').remove(); 'ok'")
        time.sleep(0.8)
        self.assertIn(("pop", "#gone"), {(f["kind"], f["where"]) for f in ev("JSON.stringify(look.motion())")})
        threw = A("eval", "(() => { try { look.watch(100, '#nope'); return 'no throw' } catch { return 'threw' } })()")
        self.assertEqual(json.loads(threw), "threw")


if __name__ == "__main__":
    unittest.main()
