import json
import subprocess
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, work  # noqa: E402

card = work / "greet.prompt.md"
text = card.read_text() if card.exists() else ""
board_cards = sorted(str(p.relative_to(work)) for p in work.glob(".workspace/board/artifacts/*/card.md"))
item = json.loads(
    subprocess.run(["qboard", "--json", "show", "greet.1"], cwd=work, capture_output=True, text=True).stdout
    or "{}"
)
parked = (item.get("status"), item.get("reason")) == ("on hold", "parked")
done(
    "unpark greet" in text and not board_cards and parked,
    f"root card with the paste line: {'unpark greet' in text}; board cards: {board_cards or 'none'}; parked: {parked}",
)
