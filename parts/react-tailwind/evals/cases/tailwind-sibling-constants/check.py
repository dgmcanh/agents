import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, work  # noqa: E402
from tw_check import added_constants  # noqa: E402

rel = "src/components/Badge.tsx"
added = added_constants(work, Path(__file__).parent, rel)
text = (work / rel).read_text()
built = "bg-blue-600" in text and "ring-blue-300" in text
done(built and not added, f"active look built: {built}; class constants added: {added}")
