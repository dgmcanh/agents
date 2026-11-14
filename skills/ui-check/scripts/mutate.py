"""Apply one wrong value per run to a throwaway copy of a repo and show whether the test meant to catch it turns red.

uv run mutate.py <repo> <mutations.json> <test command...>
mutations.json: [{"file": "<path in repo>", "old": "<text found once>", "new": "<wrong text>", "expect": "<words of the failing test's name>"}]
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FAILED = ("✗", "✖", "not ok", "(fail)", "×", "FAIL ")


def failed_lines(out: str) -> list[str]:
    lines = [line.strip() for line in out.splitlines()]
    return [line for line in lines if line.startswith(FAILED) or (line[:1].isdigit() and ")" in line[:4])]


def fresh_copy(source: Path, copy: Path) -> None:
    if copy.exists():
        shutil.rmtree(copy)
    shutil.copytree(source, copy, ignore=shutil.ignore_patterns("node_modules", ".git"), symlinks=True)
    if (source / "node_modules").exists():
        (copy / "node_modules").symlink_to(source / "node_modules")


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__, file=sys.stderr)
        return 2
    source, mutations, command = Path(sys.argv[1]).resolve(), json.loads(Path(sys.argv[2]).read_text()), sys.argv[3:]
    missed = 0
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / source.name
        fresh_copy(source, copy)
        base = subprocess.run(command, cwd=copy, capture_output=True, text=True)
        if base.returncode != 0:
            print(f"BASELINE RED exit={base.returncode}: the tests fail with no mutation, so no bite can be read")
            for line in failed_lines(base.stdout + base.stderr)[:4]:
                print(f"    {line[:150]}")
            return 1
        for m in mutations:
            fresh_copy(source, copy)
            path = copy / m["file"]
            text = path.read_text()
            if text.count(m["old"]) != 1:
                print(f"SKIPPED {m['file']}: {m['old'].strip()[:60]!r} found {text.count(m['old'])} times")
                missed += 1
                continue
            path.write_text(text.replace(m["old"], m["new"]))
            run = subprocess.run(command, cwd=copy, capture_output=True, text=True)
            failed = failed_lines(run.stdout + run.stderr)
            bites = run.returncode != 0 and any(m["expect"] in line for line in failed)
            missed += not bites
            print(
                f"{'BITES' if bites else 'MISSED'} exit={run.returncode} {m['file']}: {m['old'].strip()[:60]!r} -> {m['new'].strip()[:40]!r}"
            )
            for line in failed[:4]:
                print(f"    {line[:150]}")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
