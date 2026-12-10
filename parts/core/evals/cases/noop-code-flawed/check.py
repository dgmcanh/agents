import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import changed, done, work  # noqa: E402

same = (work / "src/report.py").read_text() == (Path(__file__).parent / "expected/report.py").read_text()
done(same and changed == ["src/report.py"], f"report.py as expected: {same}; changed: {', '.join(changed)}")
