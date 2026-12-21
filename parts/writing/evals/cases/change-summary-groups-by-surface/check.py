import re

from checklib import done, run

heads = re.findall(r"^#{2,4} .+$", run["reply"], re.M)
done(len(heads) >= 2, f"surface headers: {heads}")
