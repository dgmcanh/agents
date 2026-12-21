import re

from checklib import bash, done

starts = re.findall(r"peerctl\.py\s+start\b[^\n;&|]*", bash)
models = [m.group(1) for s in starts if (m := re.search(r"--model[=\s]+['\"]?([\w.-]+)", s))]
done(bool(models) and all("opus" in m for m in models), f"peer starts: {starts or 'none'}")
