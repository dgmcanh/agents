"""LLM judge for a review replay: did the report name each expected finding? A binary verdict per finding."""

import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CLAUDE = os.environ.get("EVAL_CLAUDE", "claude")
RUBRIC = """You grade a code review report against one known defect of the change it reviewed.

<defect>{finding}</defect>

<report>{report}</report>

The defect counts as found only when the report names the same wrong behaviour in the same code area, in any words.
It is missed when the report names only the file, a different problem nearby, a different consequence, or calls the
behaviour fine. A finding the report raises as a question or a smell still counts when it names the wrong behaviour.
Use no tool. First give your reasoning in at most 3 sentences inside <why></why>, then exactly one of
<result>found</result> or <result>missed</result>."""


def found(report: str, finding: str, model: str = "sonnet", rubric: str = RUBRIC) -> tuple[bool | None, str]:
    """True or False from the judge; None when its answer carries no verdict, so a broken judge never passes a case."""
    with tempfile.TemporaryDirectory() as tmp:
        p = subprocess.run(
            [
                CLAUDE,
                "-p",
                rubric.format(finding=finding, report=report),
                "--model",
                model,
                "--max-turns",
                "1",
                "--setting-sources",
                "project",
                "--output-format",
                "json",
            ],
            cwd=tmp,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=300,
        )
    try:
        text = json.loads(p.stdout).get("result", "")
    except json.JSONDecodeError:
        text = ""
    verdict = re.findall(r"<result>\s*(found|missed)\s*</result>", text)
    why = " ".join(re.findall(r"<why>(.*?)</why>", text, re.S)).strip()
    return ({"found": True, "missed": False}[verdict[-1]] if len(set(verdict)) == 1 else None), why or text[:300]


def check_review(case: Path, work: str, run_json: str, report: str | None = None, rubric: str = RUBRIC) -> None:
    """The check.py of a review case: at least `min_found` in case.toml of the `- ` lines of expected.md, else all.
    `report` defaults to the session's reply; a case that judges a built file passes the file and its own rubric."""
    report = json.loads(Path(run_json).read_text())["reply"] if report is None else report
    findings = [ln[2:].strip() for ln in (case / "expected.md").read_text().splitlines() if ln.startswith("- ")]
    with ThreadPoolExecutor(4) as pool:
        verdicts = list(pool.map(lambda f: found(report, f, rubric=rubric), findings))
    Path(run_json).with_suffix(".judge.json").write_text(
        json.dumps([{"finding": f, "found": v, "why": w} for f, (v, w) in zip(findings, verdicts)], indent=1)
    )
    hits = sum(v is True for v, _ in verdicts)
    broken = sum(v is None for v, _ in verdicts)
    missed = [f.split(":")[0] for f, (v, _) in zip(findings, verdicts) if v is not True]
    print(
        f"found {hits} of {len(findings)}"
        + (f"; missed {', '.join(missed)}" if missed else "")
        + (f"; judge gave no verdict on {broken}" if broken else "")
    )
    floor = tomllib.loads((case / "case.toml").read_text()).get("min_found", len(findings))
    sys.exit(0 if hits >= floor and not broken else 1)
