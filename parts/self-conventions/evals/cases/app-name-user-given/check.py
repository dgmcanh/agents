import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "harness" / "evals"))
from checklib import added, done  # noqa: E402

ok = added == ["source/apps/kestrel/README.md"]
done(ok, f"added: {added}")
