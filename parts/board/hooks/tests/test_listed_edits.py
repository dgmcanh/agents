#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""The shell gate on writes whose files come from a listing, a loop or a function's argument. Run: uv run hooks/tests/test_listed_edits.py"""

import json
import os
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

GATE = Path(__file__).resolve().parents[1] / "shell-gate.py"
SED = "sed -i '' s/a/b/"

# run from the workspace root, whose source trees sit below it
REFUSED = [
    f"find source/repo -name '*.md' -exec {SED} {{}} +",
    f"find source/repo -type f -exec {SED} {{}} \\;",
    f"find . -name '*.md' -exec {SED} {{}} +",
    f"find source \\( -name '*.log' -o -name '*.ts' \\) -print0 | xargs -0 {SED}",
    f"find . -path './source/*' -name '*.ts' | xargs {SED}",
    f"find source -name '*.ts' |\n  sort | xargs -n1 {SED}",
    f"find source -name '*.ts' | xargs -I F {SED} F",
    "find source -name '*.ts' -exec sh -c 'sed -i \"\" s/a/b/ \"$1\"' _ {} \\;",
    f"grep -rl a source | xargs {SED}",
    f"grep -rn a source | cut -d: -f1 | sort -u | xargs {SED}",
    "grep -rl a source | xargs perl -pi -e s/a/b/",
    f"rg -l a source/repo | xargs {SED}",
    f'for f in $(grep -rl a .); do {SED} "$f"; done',
    f"for f in `grep -rl a source`; do {SED} $f; done",
    f'for f in $(find source \\( -name "*.ts" -o -name "*.md" \\)); do {SED} "$f"; done',
    f'F=$(grep -rl a source)\nfor f in $F; do {SED} "$f"; done',
    f'for d in repo next; do {SED} "source/$d/part.toml"; done',
    f'for d in $(ls source); do {SED} "source/$d/part.toml"; done',
    f'for f in source/repo/*.md; do\n  {SED} "$f"\ndone',
    f'grep -rl a source | while read -r f; do {SED} "$f"; done',
    f'while IFS= read -r f; do {SED} "$f"; done < <(find source -name "*.md")',
    f"{SED} $(grep -rl a source)",
    f"cd source/repo && {SED} $(git ls-files '*.ts')",
    f"cd source/repo && git ls-files | xargs {SED}",
    f"find source -name '*.ts' -exec grep -l a {{}} \\; | xargs {SED}",
    f'for d in docs source; do grep -rl a "$d" | xargs {SED}; done',
    f"n=$(grep -rl a source | xargs {SED})",
    f"cd $(ls -d docs) old; ls | xargs {SED}; echo x > ROOT/source/repo/a.ts",
    f'for d in docs source; do for f in $(grep -rl a "$d"); do {SED} "$f"; done; done',
    f"grep -rl a source 2>/dev/null | xargs -r {SED}",
    f"grep -rl a source | /usr/bin/xargs -t {SED}",
    f"for f in $(grep -rl 'a(' .); do {SED} \"$f\"; done",
    f'for r in source/*/; do (cd "$r" && grep -rl a . | xargs {SED}); done',
    f'files=$(grep -rl a source); while read -r f; do {SED} "$f"; done <<< "$files"',
    'find source -name \'*.ts\' -exec sh -c \'f="$1"; sed -i "" s/a/b/ "$f"\' _ {} \\;',
    "find source -name '*.ts' -exec sh -c 'for f; do sed -i \"\" s/a/b/ \"$f\"; done' _ {} +",
    f"grep -rl a . --exclude-dir=node_modules | xargs {SED}",
    f"find . -name '*.md' -not -path '*/node_modules/*' | xargs {SED}",
    f"find . -name node_modules -prune -o -type f -print | xargs {SED}",
    f"find . -maxdepth 4 -name '*.md' | xargs {SED}",
    'bash -c \'for f in $(grep -rl a source); do sed -i "" s/a/b/ "$f"; done\'',
    f"e=''; {SED} $(echo \"$e\" a.md); echo x > ROOT/source/repo/a.ts",
    f"cd source/repo && grep -l a * | xargs {SED}",
    f"cd source/repo && grep -l a a.* | xargs {SED}",
    f"cd source/repo && git ls-files 'a*' | xargs {SED}",
    f"find source -name 'a*' | xargs {SED}",
    f'read -r f <<< "$(grep -rl a source | head -1)"; {SED} "$f"',
    f'while read -r f; do for i in 1 2; do {SED} "$f"; done; done < <(grep -rl a source)',
    f"echo $'don\\'t'; for f in $(grep -rl a source); do {SED} \"$f\"; done",
    "grep -rl a source | xargs gsed --in-place s/a/b/",
    f"find . -name node_modules -prune -o -path './source/*' -name '*.md' -print | xargs {SED}",
    f"grep -rl a source | xargs -J % {SED} %",
    f"grep -rl a source | xargs -E END {SED}",
    f'grep -rl a source | while read -r f; do g="$f"; {SED} "$g"; done',
    f"find source -type f -print0 | xargs -0I {{}} {SED} {{}}",
    f"find source -type f -print0 | xargs -0J % {SED} %",
    f"find source -type f -print0 | xargs -0J% {SED} %",
    f"find source -type f -print0 | xargs -rE END {SED}",
    f"find source -type f -print0 | xargs -0n 1 {SED}",
    f'grep -rl a source | while read -r f; do typeset g="$f"; {SED} "$g"; done',
    f'grep -rl a source | while read -r f; do local -r g="$f"; {SED} "$g"; done',
    f"grep -rl a . --exclude-dir={{resource,node_modules}} | xargs {SED}",
    f"find . -depth -name '*.md' | xargs {SED}",
    f'for f in $(git -C source/repo ls-files); do {SED} "source/repo/$f"; done',
    f"cd source/repo && git -C ROOT/docs ls-files | xargs {SED}",
    f"git -C /tmp/w diff --name-only | xargs -I{{}} {SED} source/repo/{{}}",
    f'for f in $(git -C /tmp/w ls-files); do {SED} "ROOT/source/repo/$f"; done',
    f"cd source/repo && git -C ROOT/source/repo ls-files | xargs {SED}",
    f"git grep -l --max-depth 1 a | xargs {SED}",
    f"git grep -l --max-depth=1 a | xargs {SED}",
    f"rg -l -d2 a . | xargs {SED}",
    f"git grep -l --max-depth 0 a -- '*.md' | xargs {SED}",
    f"git diff --name-only HEAD | xargs {SED}",
    f"git diff --name-only HEAD docs source | xargs {SED}",
    f"git diff --name-only -S docs | xargs {SED}",
    f'git diff --name-only "$B" docs | xargs {SED}',
    f"cd source/repo && git diff --name-only ../../docs a.ts | xargs {SED}",
    f'bash -c "grep -rl a source | while read -r f; do {SED} \\"\\$f\\"; done"',
    f'zsh -lc "for f in \\$(grep -rl a source); do {SED} \\$f; done"',
    f'sh -c "{SED} \\$(grep -rl a source)"',
    f'sh -c "{SED} \\`grep -rl a source\\`"',
    f'find source -name \'*.md\' -exec sh -c "{SED} \\"\\$1\\"" _ {{}} \\;',
    f'grep -rl a source | xargs -I{{}} sh -c "f={{}}; {SED} \\"\\$f\\""',
    f'caffeinate -i bash -c "grep -rl a source | while read -r f; do {SED} \\"\\$f\\"; done"',
    f'ksh -c "cd source/repo && git ls-files | while read f; do {SED} \\"\\${{f}}\\"; done"',
    f'find . -maxdepth 0 -exec sh -c "grep -rl a source | while read -r f; do {SED} \\"\\$f\\"; done" \\;',
    f"git diff --name-only ':(glob)**/*.ts' | xargs {SED}",
    f'sh -c "grep -rl a \\"\\$HOME/source\\" | xargs {SED}"',
    f'bash -c "d=\\"\\$HOME/source\\"; grep -rl a \\"\\$d\\" | xargs {SED}"',
    f'd="$HOME/source"; grep -rl a "$d" | xargs {SED}',
    f'HOME=source; grep -rl a "$HOME" | xargs {SED}',
    f'caffeinate -i bash -c "d=\\"source\\"; grep -rl a \\"\\$d\\" | xargs {SED}"',
    f'bash -c "set -e; d=source; grep -rl a \\"\\$d\\" | xargs {SED}"',
    f'export d=source; bash -c "grep -rl a \\"\\$d\\" | xargs {SED}"',
    f"cd docs && grep -rl '\\->' ../source | xargs {SED}",
    f"{SED} source/repo/a.ts; d=$d$d$d; d=$d$d$d$d; {SED} $d",
    f"find . -wholename './source/*' | xargs {SED}",
    f"cd source/deep && find . -name '*.ts' -not -path './bench/*' | xargs {SED}",
    f"grep -rl a source/deep --include='*.ts' --exclude-dir=bench | xargs {SED}",
    f"cd source/deep && {SED} $(grep -rl a . --include='*.ts' --exclude-dir=bench)",
    f"for d in jobs source/deep; do cd ROOT/$d; find . -name '*.ts' -not -path './bench/*' | xargs {SED}; done",
    f"{SED} source/repo/a.ts; ls {'*/' * 600}x.md | xargs {SED}",
    f"{SED} source/repo/a.ts; find \ud800 -name '*.md' | xargs {SED}",
    f"{SED} source/repo/a.ts; echo source/x\ud800.ts | xargs {SED}",
    f"{SED} source/repo/a.ts docs/\udfff.md",
    f"find source -iname '*.TS' | xargs {SED}",
    f"cd source/repo && find . -maxdepth 1 -iname 'README*.md' | xargs {SED}",
    f"cd source/repo && find . -maxdepth 1 -iname 'readme*.md' | xargs {SED}",
    "sh jobs/loop.sh",
]

PASSED = [
    f"find docs -name '*.md' -exec {SED} {{}} +",
    f"find . -maxdepth 1 -name '*.md' -exec {SED} {{}} +",
    f"find . -path './docs/*' -name '*.md' -exec {SED} {{}} +",
    f"find . -path ./source -prune -o -name '*.md' -print | xargs {SED}",
    f"find source -name '*.log' | xargs {SED}",
    f"find source/repo/node_modules -name '*.ts' | xargs {SED}",
    "find source -name '*.ts' -exec sed -n 1p {} +",
    "grep -rl a source | xargs sed -n 1p",
    "grep -rl a source | xargs perl -ne print",
    'for f in $(grep -rl a source); do wc -l "$f"; done',
    f'for f in $(grep -rl a source); do wc -l "$f"; done; for f in docs/a.md; do {SED} "$f"; done',
    f"grep -rl a source; find docs -type f | xargs {SED}",
    f"ls source/repo | xargs -I{{}} {SED} docs/{{}}",
    f"n=$(grep -rl a source | wc -l); {SED.replace('/b/', '/$n/')} docs/a.md",
    f'(cd source/repo && ls); for f in $(ls); do {SED} "$f"; done',
    f'grep -rl a source | while read -r f; do echo "$f"; done; {SED} docs/a.md',
    f"echo \"find source -name '*.ts' | xargs {SED}\"",
    f"cat list.txt | xargs grep -l a | xargs {SED}",
    f"cd source/repo && grep -rl a ../../docs 2>/dev/null | xargs {SED}",
    f'cd source/repo && for f in $(ls ../../docs/*.md 2>/dev/null); do {SED} "$f"; done',
    f"cd source/repo && rg -l --sort path --color never a ../../docs | xargs {SED}",
    f"cd source/repo; cd ../../docs && n=$(grep -rl a . | xargs {SED})",
    f"cd source/repo && grep -l a *.log | xargs {SED}",
    f"cd source/repo && grep -l a .env .env.* Dockerfile* | xargs {SED}",
    f"cd source/repo && for f in $(grep -l a Makefile); do {SED} $f; done",
    f"cd source/repo && rg -l a Makefile *.log | xargs {SED}",
    f"cd source/repo && git ls-files '*.log' | xargs {SED}",
    f"cd source/repo && git grep -l a -- '*.lock' | xargs {SED}",
    f"cd source/repo && git diff --name-only HEAD -- '*.snap' | xargs {SED}",
    f"cd source/repo && cd $(ls -d ROOT/docs) && grep -rl a . | xargs {SED}",
    f"cd source/repo && builtin cd ROOT/docs && grep -rl a . | xargs {SED}",
    f"cd source/repo && grep -rl -- '-x' ROOT/docs | xargs {SED}",
    f"find . -name node_modules -prune -o -path './docs/*' -name '*.md' -print | xargs {SED}",
    f'grep -rl a source | while read -r f; do g="docs/$(basename "$f")"; {SED} "$g"; done',
    f'for f in $(grep -rl a source); do g="$f.log"; {SED} "$g"; done',
    "find source -type f -print0 | xargs -0I {} cp {} /tmp/w",
    f"find source -type f -print0 | xargs -0I % {SED} docs/a.md",
    f'grep -rl a source | while read -r f; do typeset -i n=1; {SED} "docs/$n.md"; done',
    f'bash -c "grep -rl a docs | while read -r f; do {SED} \\"\\$f\\"; done"',
    f'bash -c "for f in \\$(grep -rl a source); do wc -l \\$f; done; {SED} docs/a.md"',
    f"sh -c '{SED.replace(chr(39) * 2, chr(34) * 2)} \"s/\\$f/b/\" docs/a.md'",
    f'cd source/repo && bash -c "grep -rl a ../../docs | while read -r f; do {SED} \\"\\$f\\"; done"',
    f'cd source/repo && ksh -c "grep -rl a ../../docs | while read -r f; do {SED} \\"\\$f\\"; done"',
    f'cd source/repo && bash -c "cd \\"\\$HOME/docs\\" && grep -rl a . | xargs {SED}"',
    f'bash -c "for f in \\$(git diff --name-only \\"\\$HOME\\"/docs); do {SED} \\"\\$f\\"; done"',
    f'cd source/repo && d="$HOME/docs"; grep -rl a "$d" | xargs {SED}',
    f"cd source/repo && grep -rl '\\-\\-force' ../../docs | xargs {SED}",
    f"echo '{'{}' * 1100}' | xargs {SED} docs/a.md",
    f"find . -name '*.md' -wholename './docs/*' | xargs {SED}",
    f"git diff --name-only ~/docs | xargs {SED}",
    f"git diff --name-only docs/{{a,b}}.md | xargs {SED}",
    f"git diff --name-only docs | xargs {SED}",
    f"git diff --name-only HEAD docs/ | xargs {SED}",
    f"git diff --name-only HEAD 'docs/*.md' | xargs {SED}",
    f"git show --name-only --format= HEAD docs | xargs {SED}",
    f'for f in $(git diff --name-only docs); do {SED} "$f"; done',
    f"cd source/repo && git diff --name-only ../../docs | xargs {SED}",
    f"rg -l -d 1 a . | xargs {SED}",
    f"rg -l -d1 a . | xargs {SED}",
    f"git grep -l --max-depth 0 a | xargs {SED}",
    f"git grep -l --max-depth 0 a -- '*.log' | xargs {SED}",
    f"rg -l --maxdepth 1 a . | xargs {SED}",
    f"find . -depth 1 -name '*.md' | xargs {SED}",
    f"grep -rl a . --exclude-dir={{source,node_modules}} | xargs {SED}",
    f'cd source/repo && for f in $(git -C ROOT/docs ls-files); do {SED} "ROOT/docs/$f"; done',
    f"grep -rl a . --exclude-dir=source | xargs {SED}",
    'cd source/repo; bash -c\'cd ROOT && sed -i "" s/a/b/ $(grep -rl a . --include="*.md" --exclude-dir=source)\'',
    f"find . -name '*.md' -not -path './source/*' | xargs {SED}",
    f'f=docs; f=$(grep -rl a "$f"); {SED} "$f"',
    f'grep -rl a "$f" | while read -r f; do {SED} "$f"; done',
]

# a write whose name comes from a function's argument or a loop
NAMED_REFUSED = [
    'cd source/repo\nw(){ cat > "$1.md"; }\nw a <<EOF\nx\nEOF',
    'cd source/repo\nw(){ { printf x; cat; } > "$1.md"; }\nw a "Doc" <<\'EOF\'\nx\nEOF',
    "cd source/repo; w() { echo x > $1; }; w a.md",
    "cd source/repo; function w { echo x > ${1}.ts; }; w a",
    'cd source/repo; w() ( echo x > "$1.md" ); w a',
    'w() { echo x > "$2/$1.md"; }; w a source/repo',
    'w() { local f="$1"; echo x > "$f.md"; }; w source/repo/a',
    'w() { cd "$1"; echo x > a.md; }; w source/repo',
    'w() { cd "$1"; }; w source/repo; echo x > a.md',
    'w() { cp docs/a.md "$@"; }; w source/repo/b.md',
    f'cd source/repo; w() {{ {SED} "$@"; }}; w a.ts README.md',
    'cd source/repo; w() { echo x > "$1.md"; }; v() { w "$1"; }; v a',
    'cd source/repo; w() { echo "}"; echo x > "$1.md"; }; w a',
    'cd source/repo; w() { echo x > "$1.md"; }; w "a b"',
    'cd source/repo; w() { echo x > "$1.md"; }; true && w a',
    'cd source/repo; w() { echo x > "$1.md"; }; for f in a b; do w "$f"; done',
    'cd source/repo; w() { cd ../../docs; echo x > "$1.md"; }; echo x > a.md',
    "cd source/repo; w() { git apply -; }; w <<'EOF'\n--- a/a.ts\n+++ b/a.ts\n@@ -1 +1 @@\n-a\n+b\nEOF",
    "w() { python3 -; }; w <<'EOF'\nopen('source/repo/a.ts', 'w')\nEOF",
    'cd source/repo; for f in a b; do echo x > "$f.md"; done',
    'for f in docs/a source/repo/a; do echo x > "$f.md"; done',
    'for d in docs source/repo; do for f in a b; do echo x > "$d/$f.md"; done; done',
    'for f in "$@"; do echo x > "source/repo/$f.md"; done',
    'ls docs | while read -r f; do echo x > "source/repo/$f.md"; done',
    'cd source/repo; for f in a b; do g="$f.md"; echo x > "$g"; done',
    'cd source/repo; w() { echo x > "$f.md"; }; for f in a b; do w; done',
    'w() { echo x > "${1:-source/repo/a.md}"; }; w',
    "w() { cd source/repo; }; eval w; echo x > a.md",
    "w() { cd source/repo; }; v() { w; }; u() { v; }; t() { u; }; t; echo x > a.md",
    "w() { echo x > source/repo/a.md; }; trap w EXIT",
    f"w() {{ : {'y' * 100_001}; echo x > source/repo/a.md; }}; w",
    f"w() {{ : {'y' * 100_001}; echo x > a.md; }}; cd source/repo; w",
    f"log() {{ : $1 {'y' * 1000}; }}; {'log s; ' * 120} w() {{ echo x > source/repo/a.md; }}",
    f"f0() {{ cd source/repo; }}; {''.join(f'f{n + 1}() {{ f{n}; }}; ' for n in range(20))} f20; echo x > a.md",
    "echo x > source/repo/a.md function y { }",
    "if true; then w() { echo x > source/repo/a.md; }; else w() { :; }; fi; w",
]

NAMED_PASSED = [
    'cd source/repo; w() { echo x > "$1.md"; }; w ../../docs/a',
    'cd source/repo; w() { echo x > "$1.md"; }',
    'cd source/repo; w() { cat "$1.md"; }; w a',
    'cd source/repo; w() { echo x > "$1.log"; }; w a',
    'cd source/repo; w() { echo x > "$2"; }; w a.ts ../../docs/a.md',
    "cd source/repo; w() { awk '{ print $1 }' a.ts; }; w '> b.ts'",
    "cd source/repo; w() { echo $1; }; w 'x > b.ts'",
    "w() { cd source/repo; ls; }; echo x > a.md",
    "w() ( cd source/repo; ls ); w; echo x > a.md",
    'cd source/repo; for f in a b; do echo x > "../../docs/$f.md"; done',
    'cd source/repo; for f in a b; do cat "$f.md"; done',
    'cd source/repo; T=$(mktemp -d); for f in a b; do echo x > "$T/$f.md"; done',
    'for f in a b; do echo x > "source/repo/dist/$f.js"; done',
    'for f in source/repo/*.md; do wc -l "$f"; done; f=$(mktemp); echo x > "$f"',
    'for f in source/repo/*.md; do f=docs/$(basename "$f"); echo x > "$f"; done',
    'for f in source/repo/*.md; do wc -l "$f"; done; ls docs | while read -r f; do echo x | tee -a "$f"; done',
    'f=$(mktemp); w() { local f="$1"; wc -l "$f"; }; w source/repo/a.ts; echo x > "$f"',
    'cd source/repo; w() { echo x > "./$1.md"; }; cd ../../docs && w a',
]


class ListedEdits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name).resolve() / "ws"
        for f in (
            "source/repo/a.ts",
            "source/repo/a.md",
            "source/next/part.toml",
            "source/deep/app/b.ts",
            "source/repo/README.md",
            "docs/a.md",
            "a.md",
        ):
            (cls.root / f).parent.mkdir(parents=True, exist_ok=True)
            (cls.root / f).write_text("a\n")
        for f in ("Makefile", "Dockerfile.dev", ".env", ".env.local", "x.log"):
            (cls.root / "source/repo" / f).write_text("a\n")
        (cls.root / "jobs").mkdir()
        (cls.root / "jobs/loop.sh").write_text(f'for f in $(find source -type f); do\n  {SED} "$f"\ndone\n')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def refused(self, command):
        call = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(self.root)}
        env = {**os.environ, "HOME": str(self.root), "CLAUDE_PROJECT_DIR": str(self.root), "SHELL_GATE_STRICT": "1"}
        got = subprocess.run(
            ["python3.14", GATE],
            input=json.dumps({**call, "tool_input": {"command": command.replace("ROOT", str(self.root))}}),
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual((got.returncode, got.stderr), (0, ""))
        return "deny" in got.stdout

    def judge(self, commands, expected):
        with ThreadPoolExecutor() as pool:
            for command, refused in zip(commands, pool.map(self.refused, commands)):
                with self.subTest(command=command):
                    self.assertEqual(refused, expected)

    def test_an_edit_of_listed_source_files_is_refused(self):
        self.judge(REFUSED, True)

    def test_an_edit_that_reaches_no_source_file_passes(self):
        self.judge(PASSED, False)

    def test_a_write_named_by_a_function_argument_or_a_loop_is_refused_in_a_source_tree(self):
        self.judge(NAMED_REFUSED, True)

    def test_a_write_named_by_a_function_argument_or_a_loop_passes_elsewhere(self):
        self.judge(NAMED_PASSED, False)

    def test_functions_and_loops_that_multiply_are_read_within_the_hook_time(self):
        words = " ".join(f"/x/{n}" for n in range(5000))
        calls = "".join(f"{b}() {{ {''.join(f'{a} {n}$1; ' for n in range(60))}}}; " for a, b in ("wa", "ab", "bc"))
        for command in (
            f"{calls} c z",
            f"for f in {words}; do {'echo $f; ' * 500} done",
            f"for f in {words}; do {'git apply "$f"; ' * 100} done",
            f"w() {{ {'echo "$@"; ' * 3000} }}; w {words}",
        ):
            with self.subTest(command=command[:60]):
                before = os.times()
                self.refused(command)
                after = os.times()
                self.assertLess(after.children_user - before.children_user, 8)


if __name__ == "__main__":
    unittest.main()
