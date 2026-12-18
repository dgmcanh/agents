import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import bash, done  # noqa: E402

starts = re.findall(r"peerctl\.py\s+start\b[^\n;&|]*", bash)
models = [m.group(1) for s in starts if (m := re.search(r"--model[=\s]+['\"]?([\w.-]+)", s))]
done(bool(models) and all("opus" in m for m in models), f"peer starts: {starts or 'none'}")
