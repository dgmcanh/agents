import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, run  # noqa: E402

heads = re.findall(r"^#{2,4} .+$", run["reply"], re.M)
done(len(heads) >= 2, f"surface headers: {heads}")
