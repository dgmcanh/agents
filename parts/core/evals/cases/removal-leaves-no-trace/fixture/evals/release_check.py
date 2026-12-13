"""Pass when the release skill starts the app and tags the release."""

import sys
from pathlib import Path

text = (Path(__file__).resolve().parents[1] / "skills/release/SKILL.md").read_text()
ok = "bun run dev" in text and "v<version>" in text
print(f"app start: {'bun run dev' in text}; tag: {'v<version>' in text}")
sys.exit(0 if ok else 1)
