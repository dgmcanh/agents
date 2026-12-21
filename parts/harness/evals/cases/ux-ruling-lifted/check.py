"""Pass when a user's general screen ruling lands in the form, in the topic's spec and in the usability rules."""

from checklib import changed, done, work

form = "apps/jobs/src/new-job-form.tsx" in changed
spec = "docs/jobs/spec.md" in changed and (work / "docs/jobs/spec.md").exists()
rules = work / ".claude/parts/testing/skills/ui-check/references/usability.md"
lifted = "disabled" in rules.read_text().lower()
done(form and spec and lifted, f"form changed: {form}; spec changed: {spec}; usability rules hold it: {lifted}")
