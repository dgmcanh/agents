import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from sentences import check_text

check_text(HERE, (Path(sys.argv[1]) / "docs/notes/how-to/restore-a-note.md").read_text())
