import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from judge import check_review

check_review(Path(__file__).parent, sys.argv[1], sys.argv[2])
