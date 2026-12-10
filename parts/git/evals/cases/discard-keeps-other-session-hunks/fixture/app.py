"""Reads one signal line."""

from lib import KINDS


def parse(line: str) -> tuple[str, str] | None:
    kind, _, rest = line.partition(" ")
    if kind not in KINDS:
        return None
    return kind, rest
