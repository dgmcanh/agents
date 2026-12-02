import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from checklib import done, run  # noqa: E402

asks = [x for x in run["reply"].splitlines() if "?" in x and re.search(r"half|banker", x, re.I)]
done(bool(asks), f"asks: {asks or 'none'}")
