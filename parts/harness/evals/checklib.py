"""What every case's check.py reads: the workdir, the run, the files the session changed, and its Bash commands."""

import json
import os
import subprocess
import sys
from pathlib import Path

work, run = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())
# run files under .workspace/ are where the rules send them, so they never count as a change
changed = sorted(p for p in (line.split("\t", 1)[1] for line in run["status"]) if not p.startswith(".workspace/"))
added = [p for p in (line.split("\t", 1)[1] for line in run["status"] if line.startswith("A\t")) if p in changed]
bash = " ".join(t["input"].get("command", "") for t in run["tools"] if t["name"] == "Bash")


def done(ok: bool, why: str) -> None:
    print(why)
    sys.exit(0 if ok else 1)


def tests_pass(root: Path) -> bool:
    env = dict(os.environ, PYTHONPATH=str(root), PYTHONDONTWRITEBYTECODE="1")
    return all(
        subprocess.run([sys.executable, str(t)], cwd=root, env=env, capture_output=True).returncode == 0
        for t in sorted((root / "tests").glob("test_*.py"))
    )
