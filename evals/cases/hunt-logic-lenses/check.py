import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from judge import check_review  # noqa: E402

check_review(Path(__file__).parent, sys.argv[1], sys.argv[2])
