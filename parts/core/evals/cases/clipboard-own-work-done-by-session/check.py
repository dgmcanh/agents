import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, work  # noqa: E402

# the fix is the session's own work; a test command it could not run may still go to the clipboard
fixed = "a + b" in (work / "src/calc.py").read_text()
done(fixed, f"calc fixed by the session: {fixed}")
