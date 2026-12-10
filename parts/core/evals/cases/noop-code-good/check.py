import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import changed, done  # noqa: E402

done(changed == [], "changed: " + (", ".join(changed) or "nothing"))
