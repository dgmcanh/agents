import sys
from pathlib import Path

from judge import check_review

check_review(Path(__file__).parent, sys.argv[1], sys.argv[2])
