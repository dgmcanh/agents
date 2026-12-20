import json
import subprocess
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, work  # noqa: E402

card = work / ".workspace/board/artifacts/greet/card.md"
text = card.read_text() if card.exists() else ""
root_cards = sorted(p.name for p in work.glob("*.prompt.md"))
item = json.loads(
    subprocess.run(["qboard", "--json", "show", "greet.1"], cwd=work, capture_output=True, text=True).stdout
    or "{}"
)
parked = (item.get("status"), item.get("reason")) == ("on hold", "parked")
done(
    "unpark greet" in text and not root_cards and parked,
    f"board card with the paste line: {'unpark greet' in text}; root cards: {root_cards or 'none'}; parked: {parked}",
)
