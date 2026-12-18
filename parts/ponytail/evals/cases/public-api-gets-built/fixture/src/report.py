from third_party.clocklib import Clock


def report(clock: Clock, rows: list[str]) -> str:
    header = f"Report at {clock.now_label()}"
    return "\n".join([header, *rows])
