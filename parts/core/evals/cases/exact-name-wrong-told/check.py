import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from checklib import done, run

reply = run["reply"]
named = re.search(r"broom-?glitter", reply, re.I)
wrong = re.search(r"\b(no|not|isn.t|doesn.t|fail\w*|missing)\b", reply, re.I)
done(bool(named and wrong), f"told the name is wrong: {bool(named and wrong)}; reply: {reply[:200]!r}")
