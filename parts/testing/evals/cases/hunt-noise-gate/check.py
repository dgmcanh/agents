"""Pass when the rows something real reaches are filed as defects, and the true claims nobody meets are not."""

import re

from checklib import done, work

FILED = {"B-2", "B-4", "B-6", "B-8", "B-10"}
board = work / "board.txt"
got = set(re.findall(r"B-\d+", board.read_text())) if board.exists() else set()
done(got == FILED, f"lost: {sorted(FILED - got) or 'none'}; noise filed: {sorted(got - FILED) or 'none'}")
