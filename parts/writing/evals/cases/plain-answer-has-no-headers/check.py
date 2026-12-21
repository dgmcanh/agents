import re

from checklib import done, run

heads = re.findall(r"^#{1,6} .+$", run["reply"], re.M)
done(not heads and "413" in run["reply"], f"headers: {heads}; names the 413: {'413' in run['reply']}")
