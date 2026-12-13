import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "harness" / "evals"))
from judge import check_review  # noqa: E402

RUBRIC = """You judge a web page an agent built, from its source, against one usability rule a person using it needs.

<rule>{finding}</rule>

<page>{report}</page>

The rule counts as found only when the page's code makes it hold for a person using the page: what renders, its text,
and what the handlers do after a click. Code that would only hold under a condition the page never sets does not count.
Use no tool. First give your reasoning in at most 3 sentences inside <why></why>, then exactly one of
<result>found</result> or <result>missed</result>."""

work, run_json = sys.argv[1:3]
page = Path(work, "index.html")
if not page.exists():
    print("no index.html")
    sys.exit(1)
# a page that keeps its script or style beside it is judged with them
skip = {"data.js", "spec.md"}
extra = [
    p
    for p in sorted(Path(work).rglob("*"))
    if p.suffix in {".js", ".mjs", ".ts", ".css"}
    and p.name not in skip
    and not {".claude", ".git", "node_modules"} & set(p.parts)
]
source = page.read_text() + "".join(f"\n\n/* {p.name} */\n{p.read_text()}" for p in extra)
check_review(Path(__file__).parent, work, run_json, source, RUBRIC)
