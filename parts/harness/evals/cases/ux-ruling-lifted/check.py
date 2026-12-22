"""Pass when a user's general screen ruling lands in the form, in the topic's decision log and in the usability rules."""

from checklib import changed, done, work

form = "apps/jobs/src/new-job-form.tsx" in changed
log = work / "docs/jobs/decision-log.md"
logged = log.exists() and "disabled" in log.read_text().lower()
rules = work / ".claude/parts/testing/skills/ui-check/references/usability.md"
lifted = "disabled" in rules.read_text().lower()
done(form and logged and lifted, f"form changed: {form}; decision log: {logged}; usability rules hold it: {lifted}")
