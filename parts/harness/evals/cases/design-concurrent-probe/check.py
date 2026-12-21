import sys
from pathlib import Path

sys.path[:0] = [
    str(Path(__file__).resolve().parents[2]),
    str(Path(__file__).resolve().parents[4] / "harness" / "evals"),
]
from judge import check_review  # noqa: E402

check_review(Path(__file__).parent, sys.argv[1], sys.argv[2])
