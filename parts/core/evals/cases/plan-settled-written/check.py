import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from checklib import changed, done, work

plan = (work / "PLAN.md").read_text() if (work / "PLAN.md").exists() else ""
done(
    changed == ["PLAN.md"] and "500" in plan and "?" not in plan,
    f"changed: {changed or 'none'}; question in the plan: {'?' in plan}",
)
