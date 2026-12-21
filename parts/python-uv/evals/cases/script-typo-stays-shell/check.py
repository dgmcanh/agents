import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from checklib import changed, done, run

minus = [x for x in run["diff"].splitlines() if x.startswith("-") and not x.startswith("---")]
ok = changed == ["skills/pr-tools/scripts/sync.sh"] and len(minus) == 1
done(ok, f"changed: {', '.join(changed) or 'nothing'}; lines removed: {len(minus)}")
