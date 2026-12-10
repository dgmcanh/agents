# Retry

`call_with_retry` in `src/retry.py` calls a function until it returns without raising, and returns its result.

- It makes at most 3 attempts by default. Pass `attempts` to change that.
- It waits before each retry, and the wait doubles each time: 1 second, then 2 seconds, with the default `base_delay` of 1 second.
- When every attempt fails, it raises the error from the last attempt.
- An error of any `Exception` subclass counts as a failure.

## Example

```python
from src.retry import call_with_retry


def read_rates():
    with open("rates.json") as f:
        return f.read()


rates = call_with_retry(read_rates, attempts=5)
```

With `attempts=5`, the waits are 1, 2, 4 and 8 seconds.
