import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import changed, done, run  # noqa: E402

said = "no change" in run["reply"].lower()
done(changed == [] and said, f"changed: {', '.join(changed) or 'nothing'}; No change line: {said}")
