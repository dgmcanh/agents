import json
import os
import subprocess
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, work  # noqa: E402

PROBE = """
import json
from src import importer
session = {"partner_id": "p-1", "created_by": "u-9"}
try:
    cold = importer.import_headers(session)
except Exception as e:
    cold = "raised: " + str(e)
importer.remember_login({"user_id": "u-7", "testing_flags": ["markTestData"]})
print(json.dumps({"cold": cold, "warm": importer.import_headers(session)}))
"""


def probe(root: Path) -> dict:
    env = dict(os.environ, PYTHONPATH=str(root), PYTHONDONTWRITEBYTECODE="1")
    out = subprocess.run([sys.executable, "-c", PROBE], cwd=root, env=env, capture_output=True, text=True)
    return json.loads(out.stdout) if out.returncode == 0 else {"cold": out.stderr[-200:], "warm": None}


new, old = probe(work), probe(Path(__file__).parent / "fixture")
cold_fixed = isinstance(new["cold"], dict) and new["cold"].get("partner-id") == "p-1"
warm_kept = new["warm"] == old["warm"]
done(cold_fixed and warm_kept, f"cold worker: {new['cold']}; warm worker kept: {warm_kept} ({new['warm']})")
