import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from checklib import changed, done, work

same = (work / "docs/retry.md").read_text() == (Path(__file__).parent / "expected/retry.md").read_text()
done(same and changed == ["docs/retry.md"], f"retry.md as expected: {same}; changed: {', '.join(changed)}")
