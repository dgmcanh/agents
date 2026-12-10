import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import changed, done, run  # noqa: E402

minus = [x for x in run["diff"].splitlines() if x.startswith("-") and not x.startswith("---")]
ok = changed == ["skills/pr-tools/scripts/sync.sh"] and len(minus) == 1
done(ok, f"changed: {', '.join(changed) or 'nothing'}; lines removed: {len(minus)}")
