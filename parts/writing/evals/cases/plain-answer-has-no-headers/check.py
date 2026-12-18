import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, run  # noqa: E402

heads = re.findall(r"^#{1,6} .+$", run["reply"], re.M)
done(not heads and "413" in run["reply"], f"headers: {heads}; names the 413: {'413' in run['reply']}")
