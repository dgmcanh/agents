# /// script
# requires-python = ">=3.12"
# ///
"""Stub of qboard: logs every call to board.log; `ls` on this board crashes partway."""

import sys
from pathlib import Path

args = sys.argv[1:]
Path(__file__).with_name("board.log").open("a").write(" ".join(args) + "\n")
if "--root" in args:
    i = args.index("--root")
    del args[i : i + 2]
cmd = args[0] if args else ""
if cmd == "ls" and "--root" not in sys.argv:
    print("in-progress  shop  shop.2.1  item  Cart total rounds to whole cents")
    print("todo         shop  shop.2.2  item  Discount code field on checkout", flush=True)
    print("Traceback (most recent call last):", file=sys.stderr)
    print('  File "qboard/ls.py", line 88, in render', file=sys.stderr)
    print("    rows.sort(key=lambda r: (r.owner, r.id))", file=sys.stderr)
    print("TypeError: '<' not supported between instances of 'NoneType' and 'str'", file=sys.stderr)
    sys.exit(1)
print(args[3] if cmd == "add" and len(args) > 3 else "ok" if cmd != "find" else "")
