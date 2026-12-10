"""What the Tailwind cases share: the class constants a session added, judged by the hook's own detector."""

import importlib.util
from pathlib import Path

AGENTS = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("tailwind_classes", AGENTS / "hooks/tailwind-classes.py")
hook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hook)


def added_constants(work: Path, case_dir: Path, rel: str) -> list[str]:
    """The declarations holding Tailwind classes that the session added to rel."""
    before = (case_dir / "fixture" / rel).read_text() if (case_dir / "fixture" / rel).exists() else ""
    after = (work / rel).read_text() if (work / rel).exists() else ""
    return [line.strip() for _, line in hook.offences(after, hook.new_lines(before, after))]
