import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from sentences import check_text

diff = json.loads(Path(sys.argv[2]).read_text())["diff"].splitlines()
added = "\n".join(ln[1:] for ln in diff if ln.startswith("+") and not ln.startswith("+++"))
check_text(HERE, added)
