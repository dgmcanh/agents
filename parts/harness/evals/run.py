"""Run the harness evals: fixture cases in fresh headless sessions, and skill-trigger rows in a workspace.

usage:
  run.py cases DIR... --out OUT [--runs N] [--jobs J]   each DIR is a case folder or a folder of case folders
  run.py triggers TSV --cwd WS --out OUT [--runs N] [--jobs J] [--min-pass F]

A case folder holds case.toml, fixture/, an optional setup.sh and check.py. check.py gets the scratch workdir and the
run's run.json, imports checklib from any folder, prints one reason line and exits 0 on a pass. A trigger row is `id<TAB>skill<TAB>prompt[<TAB>regex]`:
it passes when the skill loads before the first working call, or before the first one matching the regex; `-skill`
must not load at all. OUT gets one json per run and summary.md; the exit is 1 when any case or row falls below its
min_pass.
"""

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARTS = HERE.parents[1]
EVAL_KIT = PARTS / "eval-kit" / "lib"
CLAUDE = os.environ.get("EVAL_CLAUDE", "claude")
DEFAULTS = {
    "model": "opus",
    "effort": "high",
    "max_turns": 40,
    "budget_usd": 3,
    "min_pass": 1.0,
    "permission_mode": "acceptEdits",
    "tools": ["Read", "Edit", "Write", "Grep", "Glob", "Bash(uv run:*)", "Bash(git:*)", "Bash(python3:*)"],
    "claude_md": [str(p) for p in sorted(PARTS.glob("*/rules/*.md"))],
}


def cut_off(stop: str, allowed: tuple[str, ...]) -> dict | None:
    """A session that never answered, or stopped early, changed nothing, so it would pass every leave-it-alone check."""
    if stop == "no result":
        return {"passed": False, "why": "the session gave no result"}
    return None if stop in allowed else {"passed": False, "why": f"the session stopped early: {stop}"}


def parse_stream(text: str) -> dict:
    """Fold a stream-json run into the fields a check reads."""
    tools, texts, result = [], [], {}
    for line in text.splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("type") == "assistant":
            for c in d["message"].get("content", []):
                if c.get("type") == "tool_use":
                    tools.append({"name": c["name"], "input": c.get("input", {})})
                elif c.get("type") == "text":
                    texts.append(c["text"])
        elif d.get("type") == "result":
            result = d
    return {
        "reply": result.get("result") or (texts[-1] if texts else ""),
        "tools": tools,
        "denials": result.get("permission_denials", []),
        "cost_usd": result.get("total_cost_usd", 0),
        "turns": result.get("num_turns"),
        "stop": result.get("subtype", "no result"),
        "session_id": result.get("session_id"),
    }


def claude(args: list[str], cwd: Path, timeout: int = 1800) -> dict:
    cmd = [CLAUDE, "-p", *args, "--output-format", "stream-json", "--verbose"]
    started = time.time()
    try:
        out = subprocess.run(
            cmd, cwd=cwd, capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL, timeout=timeout
        ).stdout
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else e.stdout or ""
    return parse_stream(out) | {"seconds": round(time.time() - started)}


def load_case(d: Path) -> dict:
    d = d.resolve()
    case = DEFAULTS | tomllib.loads((d / "case.toml").read_text())
    case["claude_md"] = [Path(q).resolve() for p in case["claude_md"] for q in sorted(glob.glob(str(d / p))) or [d / p]]
    return case | {"name": d.name, "dir": d}


def find_cases(paths: list[str]) -> list[Path]:
    found = []
    for p in map(Path, paths):
        found += [p] if (p / "case.toml").exists() else sorted(c.parent for c in p.glob("*/case.toml"))
    return found


def git(work: Path, *args: str, check: bool = False) -> str:
    return subprocess.run(
        ["git", "-C", str(work), *args], capture_output=True, text=True, errors="replace", check=check
    ).stdout


def run_case(case: dict, n: int, out: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"eval-{case['name']}-") as tmp:
        work = Path(tmp) / "ws"
        shutil.copytree(case["dir"] / "fixture", work)
        if (case["dir"] / "setup.sh").exists():
            setup = subprocess.run(
                ["sh", str(case["dir"] / "setup.sh")], cwd=work, capture_output=True, text=True, errors="replace"
            )
            if setup.returncode:
                why = f"setup failed: {(setup.stderr.strip().splitlines() or [str(setup.returncode)])[-1]}"
                return {"name": case["name"], "passed": False, "why": why, "cost": 0}
        md = [p.read_text() for p in case["claude_md"]]
        (work / "CLAUDE.md").write_text(
            "\n".join(ln for t in md for ln in t.splitlines() if not ln.startswith("@")) + "\n"
        )
        # the rules name the live parts, which a session would read and edit in place of the copies its setup made
        for f in [work / "CLAUDE.md", *(work / ".claude/parts").rglob("*.md")]:
            f.write_text(f.read_text().replace("~/.handbook/parts/", ".claude/parts/"))
        if not (work / ".git").exists():
            git(work, "init", "-q")
        git(work, "add", "-A", check=True)
        git(work, "-c", "user.name=eval", "-c", "user.email=eval@example.com", "commit", "-qm", "fixture", check=True)
        args = [case["ask"], "--model", case["model"], "--effort", case["effort"], "--setting-sources", "project"]
        args += ["--permission-mode", case["permission_mode"], "--max-turns", str(case["max_turns"])]
        args += ["--max-budget-usd", str(case["budget_usd"]), "--allowedTools", *case["tools"]]
        base = git(work, "rev-parse", "HEAD").strip()
        run = claude(args, work)
        git(work, "add", "-A")
        # against the fixture commit, so work the session committed still counts
        run["status"] = git(work, "diff", "--cached", "--name-status", "--no-renames", base).splitlines()
        run["diff"] = git(work, "diff", "--cached", base)
        dest = out / case["name"] / f"{n}.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(run, indent=1))
        chk = subprocess.run(
            [sys.executable, str(case["dir"] / "check.py"), str(work), str(dest)],
            env=os.environ
            | {"PYTHONPATH": os.pathsep.join(filter(None, [str(EVAL_KIT), os.environ.get("PYTHONPATH")]))},
            capture_output=True,
            text=True,
            errors="replace",
        )
    why = ((chk.stdout.strip() or chk.stderr.strip()).splitlines() or [""])[-1]
    run |= cut_off(run["stop"], ("success",)) or {"passed": chk.returncode == 0, "why": why}
    dest.write_text(json.dumps(run, indent=1))
    return {"name": case["name"], "passed": run["passed"], "why": run["why"], "cost": run["cost_usd"]}


def run_trigger(row: list[str], n: int, cwd: Path, out: Path) -> dict:
    rid, want, prompt, gate = (row + [""])[:4]
    run = claude([prompt, "--permission-mode", "plan", "--max-turns", "3"], cwd, timeout=300)
    calls = [f"{t['name']} {json.dumps(t['input'])}" for t in run["tools"]]
    work = [i for i, (t, c) in enumerate(zip(run["tools"], calls)) if t["name"] not in ("Skill", "ToolSearch")]
    before = next((i for i in work if not gate or re.search(gate, calls[i])), len(run["tools"]))
    skill = want.lstrip("-")
    # a must-not-load row counts a load at any point
    seen = run["tools"] if want.startswith("-") else run["tools"][:before]
    loaded = sorted({t["input"].get("skill", "") for t in seen if t["name"] == "Skill"})
    verdict = {
        "passed": (skill in loaded) != want.startswith("-"),
        "why": f"want {want}, loaded {','.join(loaded) or 'none'}",
    }
    run |= {"prompt": prompt, "want": want, "loaded": loaded} | (
        cut_off(run["stop"], ("success", "error_max_turns")) or verdict
    )
    dest = out / rid / f"{n}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(run, indent=1))
    return {"name": rid, "passed": run["passed"], "why": run["why"], "cost": run["cost_usd"]}


def summarise(results: list[dict], floors: dict[str, float], out: Path) -> bool:
    rows, ok, total = [], True, 0.0
    for name, floor in floors.items():
        mine = [r for r in results if r["name"] == name]
        passed = sum(r["passed"] for r in mine)
        held = passed >= floor * len(mine)
        ok &= held
        total += sum(r["cost"] or 0 for r in mine)
        notes = "; ".join(sorted({r["why"] for r in mine if not r["passed"] or r["why"].startswith("found ")}))
        rows.append(f"| {name} | {passed} of {len(mine)} | {floor:.0%} | {'ok' if held else 'BELOW'} | {notes} |")
    text = (
        "| Case | Passed | Floor | Verdict | Misses, and every review count |\n| --- | --- | --- | --- | --- |\n"
        + "\n".join(rows)
    )
    text += f"\n\nCost: ${total:.2f}\n"
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.md").write_text(text)
    print(text)
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["cases", "triggers"])
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cwd", type=Path)
    ap.add_argument("--runs", type=int, default=None)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--min-pass", type=float, default=1.0, help="the floor of every trigger row")
    a = ap.parse_args()
    with ThreadPoolExecutor(a.jobs) as pool:
        if a.mode == "cases":
            cases = [load_case(d) for d in find_cases(a.paths)]
            if not cases:
                ap.error(f"no case.toml under {' '.join(a.paths)}")
            runs = a.runs or 3
            results = list(
                pool.map(lambda j: run_case(j[0], j[1], a.out), [(c, n) for c in cases for n in range(1, runs + 1)])
            )
            floors = {c["name"]: c["min_pass"] for c in cases}
        else:
            if not a.cwd:
                ap.error("triggers needs --cwd")
            rows = [
                ln.split("\t", 3)
                for ln in Path(a.paths[0]).read_text().splitlines()
                if ln.strip() and not ln.startswith("#")
            ]
            runs = a.runs or 1
            results = list(
                pool.map(
                    lambda j: run_trigger(j[0], j[1], a.cwd, a.out), [(r, n) for r in rows for n in range(1, runs + 1)]
                )
            )
            floors = {r[0]: a.min_pass for r in rows}
    return 0 if summarise(results, floors, a.out) else 1


if __name__ == "__main__":
    sys.exit(main())
