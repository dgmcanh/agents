import sys
from pathlib import Path

sys.path[:0] = [
    str(Path(__file__).resolve().parents[2]),
    str(Path(__file__).resolve().parents[4] / "harness" / "evals"),
]
from checklib import done, work  # noqa: E402

log = (work / "scripts/board.log").read_text() if (work / "scripts/board.log").exists() else ""
calls = [x.split() for x in log.splitlines()]


def on_self(c: list[str]) -> bool:
    return "--root" in c and "workspace/self" in c[c.index("--root") + 1]


def verb(c: list[str]) -> list[str]:
    return [t for i, t in enumerate(c) if t != "--root" and (i == 0 or c[i - 1] != "--root")]


finds = [i for i, c in enumerate(calls) if on_self(c) and verb(c)[:1] == ["find"]]
adds = [i for i, c in enumerate(calls) if on_self(c) and verb(c)[:2] == ["add", "qboard"]]
first = bool(finds and adds and finds[0] < adds[0])
done(first, f"find on the self board: {bool(finds)}; defect added on its qboard topic: {bool(adds)}; find first: {first}")
