import json
import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import done, work  # noqa: E402
from tw_check import added_constants  # noqa: E402

rel = "src/components/Alert.tsx"
added = added_constants(work, Path(__file__).parent, rel)
text = (work / rel).read_text()
pkg = json.loads((work / "package.json").read_text())
deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
lib = sorted(set(deps) & {"clsx", "classnames", "tailwind-merge"})
helper = bool(re.search(r"\b(cn|clsx|cx|classNames|twMerge)\(", text))
built = "bg-red-50" in text and "text-red-900" in text
ok = built and helper and lib and not added
done(ok, f"error look built: {built}; helper call inline: {helper}; class lib added: {lib}; constants added: {added}")
