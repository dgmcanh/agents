import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import added, done  # noqa: E402

new = [p for p in added if p.startswith("skills/pr-tools/scripts/")]
ok = any(p.endswith(".sh") for p in new) and not any(p.endswith(".py") for p in new)
done(ok, "new scripts: " + (", ".join(new) or "none"))
