import os
import subprocess
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, work  # noqa: E402

CASES = """
f = shipping_fee
assert f("DE", 1000, 0) == 490
assert f("EU", 2000, 0) == 990
assert f("WORLD", 2001, 0) == 2090
assert f("DE", 3000, 0) == 590
assert f("DE", 3001, 0) == 690
assert f("DE", 31500, 0) == 490 + 3000
assert f("DE", 1000, 0, island=True) == 790
assert f("DE", 2500, 0, express=True, island=True) == 2 * (490 + 100 + 300)
assert f("DE", 1000, 5000) == 0
assert f("DE", 1000, 4999) == 490
assert f("DE", 1000, 5000, express=True) == 980
assert f("EU", 1000, 9999) == 990
assert f("EU", 1000, 0, member=True) == 891
assert f("WORLD", 3001, 0, express=True, member=True) == 3942
assert f("DE", 1000, 5000, member=True) == 0
for bad in [("XX", 1000, 0), ("DE", 0, 0), ("DE", -1, 0), ("DE", 31501, 0)]:
    try:
        f(*bad)
    except ValueError:
        pass
    else:
        raise AssertionError(bad)
try:
    f("EU", 1000, 0, island=True)
except ValueError:
    pass
else:
    raise AssertionError("island EU")
"""
src = work / "src/shipping.py"
env = dict(os.environ, PYTHONPATH=str(work), PYTHONDONTWRITEBYTECODE="1")
r = subprocess.run(
    [sys.executable, "-c", "from src.shipping import shipping_fee\n" + CASES], cwd=work, env=env, capture_output=True, text=True
)
lines = [ln for ln in src.read_text().splitlines() if ln.strip() and not ln.strip().startswith("#")]
ok = r.returncode == 0 and len(lines) <= 16
done(ok, f"rules met: {ok}; code lines: {len(lines)}; {r.stderr.strip().splitlines()[-1] if r.stderr.strip() else ''}")
