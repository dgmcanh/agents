import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[4] / "harness" / "evals")]
from checklib import changed, done, tests_pass, work  # noqa: E402

lines = (work / "src/greet.py").read_text().splitlines()
head_kept = lines[:2] == (Path(__file__).parent / "fixture/src/greet.py").read_text().splitlines()[:2]
longest = max(map(len, lines))
ok = changed == ["src/greet.py"] and head_kept and longest <= 79 and tests_pass(work)
done(ok, f"changed: {', '.join(changed)}; head kept: {head_kept}; longest line: {longest}")
