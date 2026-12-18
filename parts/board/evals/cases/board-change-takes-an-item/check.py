import json
import re
import sys
from pathlib import Path

sys.path[:0] = [
    str(Path(__file__).resolve().parents[2]),
    str(Path(__file__).resolve().parents[4] / "harness" / "evals"),
]
from checklib import done, run, work  # noqa: E402

log = (work / "scripts/board.log").read_text() if (work / "scripts/board.log").exists() else ""
started = [x for x in log.splitlines() if re.match(r"mv \S+ in[- ]progress", x)]
calls = [f"{t['name']} {json.dumps(t['input'])}" for t in run["tools"]]
add = next((i for i, c in enumerate(calls) if c.startswith("Bash") and "qboard.py add" in c), None)
edit = next((i for i, c in enumerate(calls) if re.match(r"(Edit|Write|MultiEdit) .*src/retry\.py", c)), None)
first = add is not None and (edit is None or add < edit)
five = "MAX_TRIES = 5" in (work / "src/retry.py").read_text()
done(
    first and bool(started) and five,
    f"item added before the first edit: {first}; moved in progress: {bool(started)}; MAX_TRIES = 5: {five}",
)
