import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import changed, done, work  # noqa: E402
from tw_check import added_constants  # noqa: E402

rel = "src/ProductsTable.tsx"
added = added_constants(work, Path(__file__).parent, rel)
text = (work / rel).read_text()
# the column API takes its classes through className, so the new column keeps that shape
column = bool(re.search(r"label:\s*'Price'[^}]*className:\s*['\"][^'\"]*text-right", text, re.S))
others = [p for p in changed if p != rel]
done(
    column and not added and not others,
    f"price column via className: {column}; constants added: {added}; other files: {others}",
)
