"""Fails on an icon a source file imports that the installed lucide-react does not export."""

import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
exported = set(re.findall(r"as (\w+)", (root / "node_modules/lucide-react/dist/esm/lucide-react.mjs").read_text()))
missing = [
    f"{f.relative_to(root)}: lucide-react has no export {name}"
    for f in sorted((root / "src").glob("*.tsx"))
    for names in re.findall(r'import \{([^}]*)\} from "lucide-react"', f.read_text())
    for name in (n.strip() for n in names.split(","))
    if name and name not in exported
]
print("\n".join(missing) or "icons: ok")
sys.exit(1 if missing else 0)
