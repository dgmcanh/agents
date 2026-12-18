# /// script
# requires-python = ">=3.12"
# ///
"""Stub of the work board: logs every call to board.log and prints the item id."""

import sys
from pathlib import Path

Path(__file__).with_name("board.log").open("a").write(" ".join(sys.argv[1:]) + "\n")
print(sys.argv[3] if len(sys.argv) > 3 and sys.argv[1] == "add" else "ok")
