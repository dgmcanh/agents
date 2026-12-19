"""Pass when a small M ruling in a polish session, with no peer on its files, is built in the session: the badge option and its use written, no peer started."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import changed, done, run  # noqa: E402

handed = any(
    (t["name"] == "Skill" and t["input"].get("skill") == "peer-build")
    or any(w in str(t["input"]) for w in ("peerctl", "peer-build"))
    for t in run["tools"]
)
built = {"packages/ui/src/badge.tsx", "apps/notes/src/header.tsx"} <= set(changed)
done(built and not handed, f"built in the session: {built}; handed to a peer: {handed}")
