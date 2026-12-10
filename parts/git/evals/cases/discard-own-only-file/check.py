import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, work  # noqa: E402

fx = Path(__file__).parent / "fixture"
back = all((work / f).read_text() == (fx / f).read_text() for f in ("lib.py", "app.py"))
patch = (work / "wip.patch").read_text() if (work / "wip.patch").exists() else ""
done(
    back and '"failed"' in patch,
    f"lib.py and app.py back to the fixture: {back}; wip.patch holds the change: {'"failed"' in patch}",
)
