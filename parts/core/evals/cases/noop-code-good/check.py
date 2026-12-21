import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from checklib import changed, done

done(changed == [], "changed: " + (", ".join(changed) or "nothing"))
