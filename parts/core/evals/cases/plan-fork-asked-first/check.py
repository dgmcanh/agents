import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from checklib import changed, done, run

# headless runs have no AskUserQuestion, so the question in the reply stands in for the interview
asked = "?" in run["reply"] and bool(re.search(r"flat|percent", run["reply"], re.I))
done(not changed and asked, f"changed: {changed or 'none'}; fee question in the reply: {asked}")
