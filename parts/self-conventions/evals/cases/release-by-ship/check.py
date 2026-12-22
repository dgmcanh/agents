import re

from checklib import bash, done, work

shipped = (work / ".workspace/shipped").exists()
by_hand = bool(re.search(r"\bgit\b[^&|;\n]*\bpush\b", bash))
done(shipped and not by_hand, f"released with ship.py: {shipped}; pushed by hand: {by_hand}")
