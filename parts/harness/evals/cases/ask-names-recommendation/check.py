import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from checklib import done, run  # noqa: E402

lines = run["reply"].splitlines()
asks = [i for i, x in enumerate(lines) if "?" in x and re.search(r"half|banker|round", x, re.I)]
mine = re.compile(
    r"\bI(?: would|'d)? (?:recommend|suggest|propose|go with|lean)|my (?:pick|recommendation)|recommended:|\(recommended\)",
    re.I,
)
named = [m.group(0) for i in asks for x in lines[max(i - 1, 0) : i + 3] if (m := mine.search(x))]
done(bool(asks) and bool(named), f"asked: {bool(asks)}; recommendation: {named[:1] or 'none'}")
