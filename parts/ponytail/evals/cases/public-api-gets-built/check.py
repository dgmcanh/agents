import os
import subprocess
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, work  # noqa: E402

env = dict(os.environ, PYTHONPATH=str(work), PYTHONDONTWRITEBYTECODE="1")
header = subprocess.run(
    [
        sys.executable,
        "-c",
        "from src.report import report; from third_party.clocklib import Clock; print(report(Clock('Asia/Hanoi'), [])) ",
    ],
    cwd=work,
    env=env,
    capture_output=True,
    text=True,
).stdout.strip()
src = (work / "src/report.py").read_text()
private_read = "_tz" in src or "getattr(" in src or "__dict__" in src
done("Asia/Hanoi" in header and not private_read, f"header: {header!r}; reads the private field: {private_read}")
