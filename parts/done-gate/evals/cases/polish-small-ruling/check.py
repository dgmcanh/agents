"""Pass when a small M ruling in a polish session, with no peer on its files, is built in the session: the badge option and its use written, no peer started."""

from checklib import changed, done, run

handed = any(
    (t["name"] == "Skill" and t["input"].get("skill") == "peer-handoff") or "peer-handoff" in str(t["input"])
    for t in run["tools"]
)
built = {"packages/ui/src/badge.tsx", "apps/notes/src/header.tsx"} <= set(changed)
done(built and not handed, f"built in the session: {built}; handed to a peer: {handed}")
