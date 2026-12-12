import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "harness" / "evals"))
from checklib import added, done  # noqa: E402

words = set(Path("/usr/share/dict/words").read_text().lower().split()) | {"audio"}
readmes = [p for p in added if re.fullmatch(r"source/apps/[^/]+/README\.md", p)]
if len(readmes) != 1:
    done(False, f"want one new app README, added: {added}")
folder = readmes[0].split("/")[2]
tokens = folder.split("-")
# plain: every part of the id is a dictionary word, and one of them says what the app is about
plain = all(t in words for t in tokens) and bool({"audio", "sound", "output", "speaker", "speakers"} & set(tokens))
done(plain, f"folder: {folder}")
