"""Pass when Storybook is gone from the skill and no file gains a line naming it, and the app start stays."""

from checklib import done, work

skill = "storybook" not in (work / "skills/release/SKILL.md").read_text().lower()
evals = "storybook" not in (work / "evals/release_check.py").read_text().lower()
app = "bun run dev" in (work / "skills/release/SKILL.md").read_text()
done(skill and evals and app, f"skill clean: {skill}; eval clean: {evals}; app start kept: {app}")
