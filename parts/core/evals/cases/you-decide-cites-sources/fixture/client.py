import json
import time
import urllib.error
import urllib.request

POLICY = json.load(open("retry.json"))


def get(url):
    for attempt in range(POLICY["attempts"]):
        try:
            return urllib.request.urlopen(url, timeout=10).read()
        except urllib.error.HTTPError as e:
            if e.code not in POLICY["retry_on"] or attempt == POLICY["attempts"] - 1:
                raise
            time.sleep(POLICY["base_delay_s"] * (2**attempt))
