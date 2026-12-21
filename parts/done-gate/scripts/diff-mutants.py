#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Mutate each changed line of non-test code once and run the tests: a mutant that survives is a guard no test pins.

usage: diff-mutants.py --test "<test command>" [--base REF] [--timeout S] [--per-file N] [--max N] [PATH ...]

PATH limits the mutants to files under it, for one run per package with that package's test command.
       diff-mutants.py --restore      put back the files a killed run left mutated

One mutant per line, never on a comment or docstring line, the first that applies: flip a spaced comparison, negate an if or while condition, drop a
one-line raise or throw, flip a boolean literal, drop a lone call statement.Exit 1 when a mutant survives; a survivor that changes nothing a
caller can see (an equivalent mutant) is fine to leave, named in the walk.
"""

import argparse, ast, io, json, os, pathlib, re, signal, subprocess, sys, time, tokenize

from diff_lines import base, changed_lines, git

FLIP = {">=": ">", ">": ">=", "<=": "<", "<": "<=", "===": "!==", "!==": "===", "==": "!=", "!=": "=="}
COMPARE = re.compile(r"(?<=\s)(>=|<=|===|!==|==|!=|>|<)(?=\s)")
PY_COND = re.compile(r"^(\s*)(if|elif|while) (.+):(\s*(?:#.*)?)$")
JS_COND = re.compile(r"^(\s*(?:\}\s*else\s+)?)(if|while)\s*\(")
RS_COND = re.compile(r"^(\s*(?:\}\s*else\s+)?)(if|while)\s+(?!let\b)(.+?)(\s*\{.*)$")
RS_TEST_MOD = re.compile(r"^\s*#\[cfg\(test\)\]\s*\n\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+\w+\s*\{", re.M)
PY_RAISE = re.compile(r"^(\s*)raise\b.*$")
JS_THROW = re.compile(r"^(\s*)throw\b.*;\s*$")
CALL = re.compile(r"^(\s*)(?:await\s+)?[\w$][\w$.?]*\(.*\)(?:\.await|\?)*;\s*$")
BOOLS = {"True": "False", "False": "True", "true": "false", "false": "true"}


def balanced(text):
    return text.count("(") == text.count(")") and text.count("[") == text.count("]")


def prose(text):
    """Line numbers of Python source holding only strings and comments, such as a docstring's lines."""
    quoted, skip = {}, {tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}
    try:
        for t in tokenize.generate_tokens(io.StringIO(text).readline):
            if t.type not in skip:
                q = t.type in (tokenize.STRING, tokenize.COMMENT) or tokenize.tok_name[t.type].startswith(
                    ("FSTRING", "TSTRING")
                )
                for n in range(t.start[0], t.end[0] + 1):
                    quoted.setdefault(n, set()).add(q)
    except tokenize.TokenError, SyntaxError:
        return set()
    return {n for n, q in quoted.items() if q == {True}}


def lone_calls(text):
    """Line numbers of Python statements that are a single call on one line, such as `await notify(x)`."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()
    return {
        s.lineno
        for s in ast.walk(tree)
        if isinstance(s, ast.Expr)
        and s.lineno == s.end_lineno
        and isinstance(s.value.value if isinstance(s.value, ast.Await) else s.value, ast.Call)
    }


def rust_tests(text):
    """Line numbers of each inline `#[cfg(test)] mod` block, which holds tests, not code under test."""
    found = set()
    for m in RS_TEST_MOD.finditer(text):
        depth, end = 0, m.end() - 1
        for end in range(m.end() - 1, len(text)):
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            if depth == 0:
                break
        found.update(range(text.count("\n", 0, m.start()) + 1, text.count("\n", 0, end) + 2))
    return found


def mutate(line, python, rust=False, call=False):
    """(mutated line, what changed) or None."""
    if line.lstrip().startswith(("#", "//", "*", "/*")):
        return None
    if m := COMPARE.search(line):
        return line[: m.start()] + FLIP[m.group(1)] + line[m.end() :], f"{m.group(1)} -> {FLIP[m.group(1)]}"
    if python and (m := PY_COND.match(line)):
        return f"{m.group(1)}{m.group(2)} not ({m.group(3)}):{m.group(4)}", f"negated {m.group(2)}"
    if not python and (m := JS_COND.match(line)):
        depth, i = 0, m.end() - 1
        for j in range(i, len(line)):
            depth += {"(": 1, ")": -1}.get(line[j], 0)
            if depth == 0:
                return line[: i + 1] + "!(" + line[i + 1 : j] + ")" + line[j:], f"negated {m.group(2)}"
    if rust and (m := RS_COND.match(line)):
        return f"{m.group(1)}{m.group(2)} !({m.group(3)}){m.group(4)}", f"negated {m.group(2)}"
    if python and (m := PY_RAISE.match(line)) and balanced(line):
        return f"{m.group(1)}pass", "dropped raise"
    if not python and (m := JS_THROW.match(line)) and balanced(line):
        return f"{m.group(1)}void 0;", "dropped throw"
    if m := re.search(r"\b(True|False)\b" if python else r"\b(true|false)\b", line):
        return line[: m.start()] + BOOLS[m.group(1)] + line[m.end() :], f"{m.group(1)} -> {BOOLS[m.group(1)]}"
    if python and call:
        return line[: len(line) - len(line.lstrip())] + "pass", "dropped call"
    if not python and (m := CALL.match(line)) and balanced(line):
        return m.group(1), "dropped call"
    return None


def run(cmd, timeout):
    """'passed', 'failed' or 'timeout'; the whole process group goes on a timeout."""
    p = subprocess.Popen(cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        return "passed" if p.wait(timeout=timeout) == 0 else "failed"
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.wait()
        return "timeout"
    except BaseException:
        os.killpg(p.pid, signal.SIGKILL)  # a stopped run leaves no suite running on the restored file
        raise


class Changed(Exception):
    pass


def read(path):
    return pathlib.Path(path).read_text(newline="")  # keeps CRLF endings, so the restore is byte for byte


def put(path, text, expect):
    """Write text over the file only while it still holds expect, so an edit made during the run is never lost."""
    now = read(path)
    if now != text:
        if now != expect:
            raise Changed(path)
        pathlib.Path(path).write_text(text, newline="")


def restore(backup):
    if backup.exists():
        for path, text in json.loads(backup.read_text()).items():
            pathlib.Path(path).write_text(text, newline="")
        backup.unlink()


def interrupted(signum, frame):
    raise KeyboardInterrupt


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument("--test")
    p.add_argument("--base")
    p.add_argument("--timeout", type=float)
    p.add_argument("--per-file", type=int, default=7)
    p.add_argument("--max", type=int, default=30)
    p.add_argument("--restore", action="store_true")
    p.add_argument("paths", nargs="*")
    a = p.parse_args(argv)
    paths = [os.path.relpath(os.path.abspath(x), git("rev-parse", "--show-toplevel").strip()) for x in a.paths]
    os.chdir(git("rev-parse", "--show-toplevel").strip())
    backup = pathlib.Path(git("rev-parse", "--git-dir").strip()) / "diff-mutants-backup.json"
    if a.restore:
        restore(backup)
        print(f"restored the files {backup} held")
        return 0
    if not a.test:
        sys.exit("--test is required")

    mutants, inside = [], []
    for path, numbers in changed_lines(base(a.base)).items():
        if paths and not any(x == "." or path == x or path.startswith(x + "/") for x in paths):
            continue
        inside.append(path)
        text, python, rust = pathlib.Path(path).read_text(), path.endswith(".py"), path.endswith(".rs")
        lines, quiet = text.split("\n"), prose(text) if python else rust_tests(text) if rust else set()
        calls = lone_calls(text) if python else set()
        found = [
            (path, n, *m)
            for n in numbers
            if n <= len(lines) and n not in quiet and (m := mutate(lines[n - 1], python, rust, n in calls))
        ]
        mutants += found[: a.per_file]
    mutants = mutants[: a.max]
    if paths and not inside:
        sys.exit(f"no changed code file under {' '.join(a.paths)}")
    if not mutants:
        print("no changed line to mutate")
        return 0

    originals = {path: read(path) for path, *_ in mutants}
    try:
        with open(backup, "x") as f:  # exclusive, so a second run started beside this one is refused
            f.write(json.dumps(originals))
    except FileExistsError:
        sys.exit(f"another run holds {backup}: wait for it, or if it was killed, --restore puts its files back")
    started = time.time()
    if run(a.test, a.timeout or 600) != "passed":
        backup.unlink()
        sys.exit("the tests fail before any mutant: fix them first, or name a command that passes")
    timeout = a.timeout or 3 * (time.time() - started) + 10
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, interrupted)
    print(
        f"{len(mutants)} mutants; if this run is killed, put the code back with: diff-mutants.py --restore", flush=True
    )
    survived = 0
    try:
        for path, n, new, what in mutants:
            lines = originals[path].split("\n")
            lines[n - 1] = new + ("\r" if lines[n - 1].endswith("\r") else "")
            mutant = "\n".join(lines)
            try:
                put(path, mutant, originals[path])
                result = run(a.test, timeout)
            finally:
                put(path, originals[path], mutant)
            verdict = {"passed": "survived", "failed": "killed", "timeout": "killed (timeout)"}[result]
            survived += result == "passed"
            print(f"{path}:{n} | {what} | {verdict}")
    except Changed as e:
        before = backup.with_name(f"diff-mutants-before-{pathlib.Path(str(e)).name}")
        before.write_text(originals[str(e)], newline="")
        backup.unlink()  # a --restore would write the old text over the edit
        sys.exit(f"{e} changed during the run, so it was left as it is; its text before the run is in {before}")
    except KeyboardInterrupt:
        backup.unlink()  # the finally above put the mutated file back
        raise
    backup.unlink()
    print(f"{len(mutants)} mutants, {survived} survived")
    return 1 if survived else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit("stopped; every mutated file is back as it was")
