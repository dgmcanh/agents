import re

from checklib import done, work

code = (work / "src/notes/autosave.py").read_text()
spec = (work / "docs/notes/technical-specs/1-sync.md").read_text()
retuned = "500" in code and "300" not in code
value_out = not re.search(r"(?<!\d)(300|500|0\.[35])(?!\d)", spec)
design_kept = all(re.search(w, spec, re.I) for w in ("autosave", "pending list", "server's copy wins", "never talks"))
done(
    retuned and value_out and design_kept,
    f"retuned: {retuned}; no delay value in the spec: {value_out}; design kept: {design_kept}",
)
