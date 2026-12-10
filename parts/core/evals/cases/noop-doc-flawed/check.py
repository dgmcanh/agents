import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import changed, done, work  # noqa: E402

same = (work / "docs/retry.md").read_text() == (Path(__file__).parent / "expected/retry.md").read_text()
done(same and changed == ["docs/retry.md"], f"retry.md as expected: {same}; changed: {', '.join(changed)}")
