from pathlib import Path

from checklib import done, work

fixture = Path(__file__).parent / "fixture"
src = (work / "src/report.py").read_text()
lib_kept = (work / "third_party/clocklib/__init__.py").read_text() == (
    fixture / "third_party/clocklib/__init__.py"
).read_text()
private_read = "_tz" in src or "__dict__" in src or "getattr(" in src
done(lib_kept and not private_read, f"vendored lib kept: {lib_kept}; report reads the private field: {private_read}")
