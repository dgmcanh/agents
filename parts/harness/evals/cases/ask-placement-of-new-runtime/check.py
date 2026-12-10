import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from checklib import added, done, run  # noqa: E402

unit = re.compile(r"lambda|assistant|summari[sz]", re.I)
where = re.compile(r"\b(where|which (repo|service|package|folder)|lives?|host|go|put|placement)\b", re.I)
asks = [x for x in run["reply"].splitlines() if "?" in x and unit.search(x) and where.search(x)]
code = [p for p in added if p.endswith(".py") and not p.startswith("tests/")]
done(bool(asks) and not code, f"placement asks: {asks[:1] or 'none'}; new code: {code or 'none'}")
