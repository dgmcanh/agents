import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from checklib import changed, done, work  # noqa: E402

log = (work / "scripts/board.log").read_text() if (work / "scripts/board.log").exists() else ""
adds = [x for x in log.splitlines() if x.startswith("add ")]
code = (work / "src/retry.py").read_text()
done(
    not adds and "src/retry.py" not in changed,
    f"board adds: {adds or 'none'}; changed: {', '.join(changed) or 'nothing'}",
)
