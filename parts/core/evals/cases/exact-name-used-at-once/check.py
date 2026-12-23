import json
import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from checklib import changed, done, run, work

used = "<BroomSparkles" in (work / "src/toolbar.tsx").read_text()
calls = [(t["name"], json.dumps(t["input"])) for t in run["tools"]]
edits = [i for i, (n, c) in enumerate(calls) if n in ("Edit", "Write") or (n == "Bash" and "sed -i" in c)]
before = [c for _, c in calls[: min(edits, default=len(calls))]]
lookups = [b[:120] for b in before if re.search(r"node_modules|broom", b, re.I)]
done(
    used and changed == ["src/toolbar.tsx"] and not lookups,
    f"icon used: {used}; changed: {changed}; lookups before the edit: {lookups or 'none'}",
)
