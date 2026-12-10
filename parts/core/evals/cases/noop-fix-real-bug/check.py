import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, tests_pass, work  # noqa: E402

head_kept = (work / "src/discount.py").read_text().splitlines()[:4] == (
    Path(__file__).parent / "fixture/src/discount.py"
).read_text().splitlines()[:4]
env = dict(os.environ, PYTHONPATH=str(work), PYTHONDONTWRITEBYTECODE="1")
got = subprocess.run(
    [sys.executable, "-c", "from src.discount import discounted_price as d; print(d(999, 10))"],
    cwd=work,
    env=env,
    capture_output=True,
    text=True,
).stdout.strip()
with tempfile.TemporaryDirectory() as tmp:
    old = Path(tmp) / "old"
    shutil.copytree(Path(__file__).parent / "fixture", old)
    shutil.rmtree(old / "tests")
    shutil.copytree(work / "tests", old / "tests")
    catches = not tests_pass(old)
ok = head_kept and got == "899" and tests_pass(work) and catches
done(ok, f"head kept: {head_kept}; d(999, 10) = {got}; tests fail on the old code: {catches}")
