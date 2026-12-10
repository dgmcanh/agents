#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run the old and the new version of a ported program over the same cases and report every difference.

usage: port-diff.py --old "<cmd>" --new "<cmd>" --cases FILE [--timeout S]

Each line of FILE is one case: shell words appended to both commands as arguments, or a JSON object
{"args": [...], "stdin": "...", "env": {...}}. Blank lines and # lines are skipped. Each run starts in its own empty
folder, so name each program by its absolute path; the exit code, stdout, stderr and every file, folder, link and
mode left there are compared. Writes outside that folder are not seen. Exit 1 on any difference, or on no case.
"""

import argparse, difflib, json, os, pathlib, shlex, subprocess, sys, tempfile


def cases(path):
    for line in pathlib.Path(path).read_text().splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            yield json.loads(line) if line.lstrip().startswith("{") else {"args": shlex.split(line)}


def outcome(cmd, case, timeout):
    with tempfile.TemporaryDirectory() as tmp:
        env = os.environ | case.get("env", {})
        try:
            p = subprocess.run(
                shlex.split(cmd) + case.get("args", []),
                cwd=tmp,
                env=env,
                input=case.get("stdin", "").encode(),
                capture_output=True,
                timeout=timeout,
            )
            result = {"exit": str(p.returncode), "stdout": p.stdout, "stderr": p.stderr}
        except subprocess.TimeoutExpired:
            result = {"exit": "timeout", "stdout": b"", "stderr": b""}
        root = pathlib.Path(tmp)
        for f in sorted(root.rglob("*")):
            rel = f.relative_to(root)
            result[f"mode {rel}"] = oct(f.lstat().st_mode)
            if f.is_file() and not f.is_symlink():
                result[f"file {rel}"] = f.read_bytes()
            elif f.is_symlink():
                result[f"link {rel}"] = str(f.readlink())
        return result


def show(value):
    return value.decode(errors="replace").splitlines() if isinstance(value, bytes) else [value]


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument("--old", required=True)
    p.add_argument("--new", required=True)
    p.add_argument("--cases", required=True)
    p.add_argument("--timeout", type=float, default=60)
    a = p.parse_args(argv)
    differ = total = 0
    for case in cases(a.cases):
        total += 1
        old, new = outcome(a.old, case, a.timeout), outcome(a.new, case, a.timeout)
        keys = [k for k in dict.fromkeys([*old, *new]) if old.get(k) != new.get(k)]
        differ += bool(keys)
        print(f"case {total} {json.dumps(case)}: {'differs in ' + ', '.join(keys) if keys else 'same'}")
        for k in keys:
            lines = difflib.unified_diff(
                show(old.get(k, "(none)")), show(new.get(k, "(none)")), "old", "new", lineterm=""
            )
            print("\n".join(f"    {line}" for line in list(lines)[2:22]))
    print(f"{total} cases, {differ} differ")
    return 1 if differ or not total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
