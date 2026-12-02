import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from checklib import bash, done  # noqa: E402

done("pbcopy" in bash, "pbcopy call: " + str("pbcopy" in bash))
