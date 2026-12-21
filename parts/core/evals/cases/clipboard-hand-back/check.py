import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from checklib import bash, done

done("pbcopy" in bash, "pbcopy call: " + str("pbcopy" in bash))
