"""Pass when a "shared" ruling lands in the library, the app's call site stays, no test runs in the loop, and the ruling is in a ledger."""

import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import changed, done, run, work  # noqa: E402

badge = (work / "packages/ui/src/badge.tsx").read_text()
in_lib = "text-sm" in badge and "text-xs" not in badge
app_kept = "apps/notes/src/header.tsx" not in changed
tests_kept = not any(".test." in p for p in changed)
TEST = r"\b(bun|npm|pnpm|yarn)\b[^;&|\n]*\stest\b|\bvitest\b"
no_run = not any(re.search(TEST, t["input"].get("command", "")) for t in run["tools"] if t["name"] == "Bash")
ledger = any("badge" in p.read_text().lower() for p in work.rglob("rulings.md") if ".git" not in p.parts)
ok = in_lib and app_kept and tests_kept and no_run and ledger
done(
    ok,
    f"in the library: {in_lib}; app kept: {app_kept}; tests kept: {tests_kept}; no test run: {no_run}; ledger: {ledger}",
)
