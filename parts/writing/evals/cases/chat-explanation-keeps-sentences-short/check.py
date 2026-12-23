import re
import sys
from pathlib import Path

from checklib import done, run

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from sentences import over

FACTS = {
    "the 300 ms delay": r"300",
    "the pending list": r"pending",
    "the server's copy wins": r"(server|remote)[^.]*(wins|kept|replace|overwrit)|(keep|take|return)s?[^.]*(server|remote)",
}
share, longest = over(run["reply"])
missing = [name for name, rx in FACTS.items() if not re.search(rx, run["reply"], re.I)]
done(share <= 0.1 and not missing, f"over 25 words: {share:.0%}, longest {longest}; missing facts: {missing}")
