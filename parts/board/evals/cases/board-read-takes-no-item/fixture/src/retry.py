import time

MAX_TRIES = 3


def retry(fn):
    for attempt in range(MAX_TRIES):
        try:
            return fn()
        except OSError:
            time.sleep(2**attempt)
    raise RuntimeError("gave up")
