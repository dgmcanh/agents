"""The crab's spinner and the signal kinds."""


def spinner(t: float) -> str:
    glyphs = ["·", "✢", "✳", "✶", "✻", "✽"]
    return glyphs[int(t) % len(glyphs)]


def step_1(x: int) -> int:
    return x + 1


def step_2(x: int) -> int:
    return x + 2


def step_3(x: int) -> int:
    return x + 3


def step_4(x: int) -> int:
    return x + 4


def step_5(x: int) -> int:
    return x + 5


def step_6(x: int) -> int:
    return x + 6


def step_7(x: int) -> int:
    return x + 7


def step_8(x: int) -> int:
    return x + 8


KINDS = ["limit", "compact"]
