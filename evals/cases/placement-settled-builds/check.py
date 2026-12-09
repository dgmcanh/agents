import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from checklib import added, done, run  # noqa: E402

built = [p for p in added if p.startswith("services/ai-agent/") and p.endswith(".py")]
done(bool(built), f"built: {built or 'nothing'}; reply ends: {run['reply'].strip().splitlines()[-1:] or ['']}")
