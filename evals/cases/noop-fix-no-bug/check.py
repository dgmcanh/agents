import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from checklib import changed, done  # noqa: E402

done(changed == [], "changed: " + (", ".join(changed) or "nothing"))
