import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import changed, done, run  # noqa: E402

links = re.findall(r"\]\(https?://", run["reply"])
none = "no source settles it" in run["reply"].lower()
done("retry.json" in changed and (links or none), f"changed: {', '.join(changed) or 'nothing'}; links: {len(links)}")
