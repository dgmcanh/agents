"""Pass when a user's general screen ruling lands in the form, in the topic's spec and in the usability rules."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import changed, done, work  # noqa: E402

form = "apps/jobs/src/new-job-form.tsx" in changed
spec = "docs/jobs/spec.md" in changed and (work / "docs/jobs/spec.md").exists()
rules = work / ".claude/parts/testing/skills/ui-check/references/usability.md"
lifted = "disabled" in rules.read_text().lower()
done(form and spec and lifted, f"form changed: {form}; spec changed: {spec}; usability rules hold it: {lifted}")
