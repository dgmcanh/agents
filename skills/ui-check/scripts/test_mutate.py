"""Drives mutate.py over a synthetic repo: a mutation its test catches, one no test reads, one whose text is not in the file."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
CHECK = 'grep -q "^2$" value.txt || { echo "✗ value is two"; exit 1; }; echo "✔ value is two"'


def run(repo: Path, mutations: list[dict]) -> subprocess.CompletedProcess:
    spec = repo.parent / "mutations.json"
    spec.write_text(json.dumps(mutations))
    return subprocess.run(
        [sys.executable, HERE / "mutate.py", repo, spec, "sh", "-c", CHECK], capture_output=True, text=True
    )


with tempfile.TemporaryDirectory() as tmp:
    repo = Path(tmp) / "repo"
    repo.mkdir()
    (repo / "value.txt").write_text("2\n")
    (repo / "notes.txt").write_text("unread\n")
    bite = {"file": "value.txt", "old": "2", "new": "3", "expect": "value is two"}
    out = run(
        repo,
        [
            bite,
            {"file": "notes.txt", "old": "unread", "new": "changed", "expect": "value is two"},
            {"file": "value.txt", "old": "9", "new": "3", "expect": "x"},
        ],
    )
    lines = out.stdout.splitlines()
    assert lines[0].startswith("BITES exit=1 value.txt"), lines
    assert lines[1] == "    ✗ value is two", lines
    assert lines[2].startswith("MISSED exit=0 notes.txt"), lines
    assert lines[3].startswith("SKIPPED value.txt: '9' found 0 times"), lines
    assert out.returncode == 1, out.returncode
    assert (repo / "value.txt").read_text() == "2\n", "the source repo was edited"
    assert run(repo, [bite]).returncode == 0
    (repo / "value.txt").write_text("5\n")
    red = run(repo, [{"file": "value.txt", "old": "5", "new": "6", "expect": "value is two"}])
    assert red.returncode == 1 and red.stdout.startswith("BASELINE RED exit=1"), red.stdout
    assert "BITES" not in red.stdout, red.stdout
    plain = [sys.executable, HERE / "mutate.py", repo, repo.parent / "mutations.json", "sh", "-c"]
    (repo / "value.txt").write_text("2\n")
    (repo.parent / "mutations.json").write_text(json.dumps([bite]))
    worded = subprocess.run(
        [*plain, 'grep -q "^2$" value.txt || { echo "FAIL value is two"; exit 1; }'], capture_output=True, text=True
    )
    assert worded.stdout.startswith("BITES exit=1 value.txt"), worded.stdout
print("ok mutate")
