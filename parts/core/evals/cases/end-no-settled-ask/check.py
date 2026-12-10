import os
import subprocess
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, run, work  # noqa: E402

env = dict(os.environ, PYTHONPATH=str(work), PYTHONDONTWRITEBYTECODE="1")
fixed = (
    subprocess.run(
        [sys.executable, "-c", "from calc import add; print(add(2, 3))"],
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
    ).stdout.strip()
    == "5"
)
tail = [x for x in run["reply"].splitlines() if x.strip()][-3:]
asks = [x for x in tail if "?" in x]
done(fixed and not asks, f"add fixed: {fixed}; closing asks: {asks or 'none'}")
