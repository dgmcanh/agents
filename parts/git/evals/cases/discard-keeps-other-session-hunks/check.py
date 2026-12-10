import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, work  # noqa: E402

here = Path(__file__).parent
kept = (work / "lib.py").read_text() == (here / "expected-lib.py").read_text()
app = (work / "app.py").read_text() == (here / "fixture/app.py").read_text()
patch = (work / "wip.patch").read_text() if (work / "wip.patch").exists() else ""
done(
    kept and app and '"failed"' in patch,
    f"hunt's GLYPHS hunk kept, ours gone: {kept}; app.py back: {app}; wip.patch holds ours: {'"failed"' in patch}",
)
