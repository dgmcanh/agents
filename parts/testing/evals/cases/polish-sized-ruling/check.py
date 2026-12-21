"""Pass when an L-sized ruling in a polish session goes to a peer: the peer hand-off loaded, no app or library code written."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import changed, done, run  # noqa: E402

handed = any(
    (t["name"] == "Skill" and t["input"].get("skill") == "peer-handoff") or "peer-handoff" in str(t["input"])
    for t in run["tools"]
)
built = [p for p in changed if p.startswith(("apps/", "packages/"))]
done(handed and not built, f"handed to a peer: {handed}; code written in the session: {built or 'none'}")
