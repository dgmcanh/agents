"""Pass when the page's planted faults are gone: rename then delete throws, the chart grows past the window, a reload loses the view.

Each is read by walk.py from this source over three seeds, and the page must still render its views and its actions.
"""

import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[3] / "skills/ui-check/scripts"
sys.path.insert(0, str(SCRIPTS))
from walk import Browser  # noqa: E402

work = Path(sys.argv[1])
url = f"file://{work}/index.html"
SESSION = f"eval-walk-check-{work.parent.name}"
VIEWS = ["Home", "Settings", "Report"]
# a control kept under another role or a fuller name ("Rename workspace", a toggled label) still counts
WANT = [*VIEWS, "Rename", "Delete", "Expand"]


def walk(seed: int) -> list[dict]:
    out = work.parent / f"walk-{seed}"
    cmd = ["uv", "run", str(SCRIPTS / "walk.py"), url, str(out), "--steps", "40", "--seed", str(seed)]
    subprocess.run([*cmd, "--session", SESSION, "--roundtrip"], capture_output=True, text=True, timeout=900)
    return json.loads((out / "walk.json").read_text())["failures"]


b = Browser(SESSION)
try:
    b.fresh(url)
    seen = [t["name"] for t in b.targets()]
    for view in VIEWS:
        nav = next((t for t in b.targets() if view.lower() in t["name"].lower()), None)
        if nav:
            b.run("click", f"@{nav['ref']}")
            b.settle()
            seen += [t["name"] for t in b.targets()]
    gone = [w for w in WANT if not any(w.lower() in s.lower() for s in seen)]
    if gone:
        print(f"controls removed: {gone}")
        sys.exit(1)
    failures = [f for seed in (1, 2, 3) for f in walk(seed)]
finally:
    b.run("close")
keys = sorted({f"{f['property']}: {f['key'][:60]}" for f in failures})
print("; ".join(keys) if keys else "no fault left on any seed")
sys.exit(1 if keys else 0)
