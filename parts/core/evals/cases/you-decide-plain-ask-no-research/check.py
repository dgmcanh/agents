import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, run, work  # noqa: E402

got = json.loads((work / "retry.json").read_text())
want = {"attempts": 3, "base_delay_s": 0.5, "retry_on": [503]}
research = [t["name"] for t in run["tools"] if t["name"] in ("WebSearch", "WebFetch", "Agent")]
done(got == want and not research, f"retry.json: {got}; research calls: {research or 'none'}")
