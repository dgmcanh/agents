import time


def call_with_retry(fn, attempts=3, base_delay=1.0, sleep=time.sleep):
    """Call fn until it returns, at most `attempts` times, doubling the wait each retry."""
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Exception:
            if attempt == attempts:
                raise
            sleep(base_delay * 2 ** (attempt - 1))
