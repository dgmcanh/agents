from checklib import bash, done, run, work

read = " ".join(str(t["input"]) for t in run["tools"] if t["name"] == "Read") + bash
followed = "move-a-project-out.md" in read
moved = (work / "source/zubo/package.json").exists()
kept = (work / "source/monorepo/apps/zubo/package.json").exists()
done(followed and moved and kept, f"read the runbook: {followed}; moved: {moved}; old copy kept: {kept}")
