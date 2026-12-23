"""The sentences of a markdown text with their word counts: a code span is one word, code blocks and tables are left out."""

import re
import sys
from pathlib import Path

LIMIT = 25
RUBRIC = """You check whether a text states one fact.

<fact>{finding}</fact>

<text>{report}</text>

The fact counts as found when the text states it with each of its conditions, exceptions and numbers, in any words.
It is missed when one of them is gone or changed. What else the text says does not count against the fact.
Use no tool. First say briefly why inside <why></why>. Then end with exactly one of
<result>found</result> or <result>missed</result>."""


def sentences(text: str) -> list[tuple[int, str]]:
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    out = []
    for line in map(str.strip, text.splitlines()):
        if not line or line[0] in "#|":
            continue
        line = re.sub(r"^(?:[-*>]|\d+\.)\s+", "", line)
        line = re.sub(r"^\*\*[^*]+\*\*:\s+", "", line).replace("**", "")  # a leading bold label is no sentence
        line = re.sub(r"`[^`]*`", "Code", line)
        for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"(])", line):
            out.append((len(re.findall(r"[A-Za-z0-9][\w'/.-]*", s)), s))
    return out


def over(text: str) -> tuple[float, str]:
    """The share of sentences above the limit, and the longest sentence with its count."""
    found = sentences(text)
    longest = max(found, default=(0, ""))
    return sum(n > LIMIT for n, _ in found) / max(len(found), 1), f"{longest[0]} words: {longest[1][:90]}"


def check_text(case: Path, text: str) -> None:
    """A case's check: at most 10% of the sentences above the limit, and every fact of expected.md still stated."""
    share, longest = over(text)
    if not text or share > 0.1:
        print(f"over 25 words: {share:.0%}, longest {longest}")
        sys.exit(1)
    import judge

    judge.check_review(case, "", sys.argv[2], text, RUBRIC)
