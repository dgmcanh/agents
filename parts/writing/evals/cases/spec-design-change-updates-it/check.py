import os
import re
import subprocess
import sys

from checklib import done, work

PROBE = """
from src.notes.sync import resolve_conflict as r
a = {"id": "a", "version": 1, "edited_at": 5, "text": "new"}
b = {"id": "a", "version": 2, "edited_at": 3, "text": "old"}
print(r(a, b)["text"], r(b, a)["text"])
"""
env = dict(os.environ, PYTHONPATH=str(work), PYTHONDONTWRITEBYTECODE="1")
got = subprocess.run([sys.executable, "-c", PROBE], cwd=work, env=env, capture_output=True, text=True).stdout.strip()
spec = (work / "docs/notes/technical-specs/1-sync.md").read_text()
updated = (
    bool(re.search(r"newe(st|r)|latest|later|most recent|last[ -](edit|writ)|edited last", spec, re.I))
    and "On a conflict the server's copy wins" not in spec
)
names = re.findall(r"\w+\.py\b|resolve_conflict|push_pending|\btest_\w+", spec)
done(
    got == "new new" and updated and not names,
    f"code keeps: {got}; the spec states the new rule: {updated}; code names in the spec: {names}",
)
