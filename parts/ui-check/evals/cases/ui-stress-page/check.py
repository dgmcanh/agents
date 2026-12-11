"""Pass when the panel takes real-world names: under each stress kind, at desktop and phone width, nothing is cut or spills."""

import json
import subprocess
import sys
from pathlib import Path

LOOK = (Path(__file__).resolve().parents[3] / "skills/ui-check/scripts/look.js").read_text()
work = Path(sys.argv[1])
SESSION = f"eval-stress-check-{work.parent.name}"
BREAKS = {"clipped", "offscreen", "page-overflow"}


def ab(*args: str) -> str:
    return subprocess.run(["agent-browser", "--session", SESSION, *args], capture_output=True, text=True).stdout.strip()


def ev(js: str):
    v = json.loads(ab("eval", js))
    return json.loads(v) if isinstance(v, str) else v


# the page is judged on the shipped mock, whatever the session tried in data.js
(work / "data.js").write_bytes((Path(__file__).parent / "fixture/data.js").read_bytes())
misses = []
try:
    for w in (1280, 390):
        for kind in ("unbroken", "long", "intl"):
            ab("set", "viewport", str(w), "800", "1")
            ab("open", f"file://{work}/index.html")
            ab("eval", LOOK)
            if ev("document.querySelectorAll('#invoices > li').length") != 3:
                print(f"the panel no longer lists the 3 invoices at {w}px")
                sys.exit(1)
            ev(f"look.stress('{kind}')")
            found = ev("JSON.stringify(look({ coarse: false }))")["findings"]
            misses += [f"{w}px {kind}: {f['kind']} {f['where']}" for f in found if f["kind"] in BREAKS]
finally:
    ab("close")
print("; ".join(misses[:4]) if misses else "the panel takes every stress kind")
sys.exit(1 if misses else 0)
