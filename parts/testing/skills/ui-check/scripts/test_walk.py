# /// script
# requires-python = ">=3.14"
# ///
"""Drives walk.py over fixtures/walk.html: each planted fault is found and shrunk to its shortest path, a clean page gives none."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parent.resolve()
PAGE = f"file://{HERE}/fixtures/walk.html"
TMP = Path(tempfile.mkdtemp(prefix="test-walk-"))
SESSION = f"walkcheck-{os.getpid()}"


def walk(name: str, url: str, seed: int, steps: int = 30) -> dict:
    out = TMP / name
    cmd = ["uv", "run", str(HERE / "walk.py"), url, str(out), "--steps", str(steps), "--seed", str(seed)]
    subprocess.run([*cmd, "--session", SESSION, "--roundtrip"], capture_output=True, text=True, timeout=1200)
    return json.loads((out / "walk.json").read_text())


def found(r: dict) -> list[tuple[str, str, tuple]]:
    return sorted(
        (f["property"], f["key"], tuple(a.get("name", a["verb"]) for a in f["shrunk"])) for f in r["failures"]
    )


class Walk(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        subprocess.run(["agent-browser", "--session", SESSION, "close"], capture_output=True)
        shutil.rmtree(TMP, ignore_errors=True)

    def test_each_planted_fault_is_found_at_its_shortest_path_with_its_own_shot(self):
        r = walk("faulty", f"{PAGE}#start", 1, 60)
        self.assertEqual(
            found(r),
            [
                ("console-error", "lost before next", ("Next",)),
                ("look-broken", "page-overflow html", ("Report", "Expand chart")),
                ("page-error", "Error: count is 2", ("Add", "Add")),
                ("page-error", "Error: print failed", ("Report", "Print")),
                ("page-error", "Error: report view fails on load", ("Report",)),
                ("page-error", "Error: workspace is undefined", ("Settings", "Delete workspace")),
                ("url-roundtrip", f"file://{HERE}/fixtures/walk.html?view=report", ("Report",)),
            ],
        )
        shots = [f["shot"] for f in r["failures"]]
        self.assertEqual(len(set(shots)), len(shots))
        self.assertTrue(all(Path(s).exists() for s in shots))

    def test_a_page_with_no_fault_gives_none_even_when_the_walk_goes_back_past_its_start(self):
        for seed in (1, 3):
            with self.subTest(seed=seed):
                self.assertEqual(walk(f"safe-{seed}", f"{PAGE}?safe", seed)["failures"], [])
        listed = subprocess.run(["agent-browser", "session", "list"], capture_output=True, text=True).stdout
        self.assertNotIn(SESSION, listed.split())

    def test_a_fault_from_stored_data_or_the_first_load_shrinks_to_what_a_clean_start_needs(self):
        store = f"file://{HERE}/fixtures/walk-store.html"
        self.assertIn(("page-error", "Error: stored count is 2", ("Add", "Add")), found(walk("store", store, 1, 20)))
        self.assertEqual(found(walk("boom", f"{store}?boom", 1, 5)), [("page-error", "Error: boom on load", ())])

    def test_shrink_drops_a_step_that_only_a_later_dropped_step_needed(self):
        # Rename shows only on Settings and Add only on Home; two Adds fail
        def replay(_b, _url, path, _base, _want):
            view, adds = "home", 0
            for a in path:
                name = a["name"]
                if name in ("Settings", "Home"):
                    view = name.lower()
                elif (name == "Rename") != (view == "settings"):
                    return False
                adds += name == "Add"
            return adds >= 2

        sys.path.insert(0, str(HERE))
        import walk as w

        w.replay, real = replay, w.replay
        try:
            path = [{"name": n} for n in ("Add", "Settings", "Rename", "Home", "Add")]
            self.assertEqual([a["name"] for a in w.shrink(None, "", path, set(), ())], ["Add", "Add"])
        finally:
            w.replay = real

    def test_a_page_of_number_and_range_inputs_is_no_dead_end(self):
        self.assertEqual(walk("inputs", f"file://{HERE}/fixtures/walk-inputs.html", 1, 10)["failures"], [])

    def test_the_same_seed_walks_the_same_path(self):
        a, b = (walk(f"again-{n}", PAGE, 2)["failures"] for n in (1, 2))
        self.assertEqual([f["path"] for f in a], [f["path"] for f in b])


if __name__ == "__main__":
    unittest.main()
