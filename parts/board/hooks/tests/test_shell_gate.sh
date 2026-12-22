#!/bin/sh
# Builds a workspace with a board and a worktree on a ticket branch, then checks the gate refuses and allows; FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/../.." && pwd)
q() { qboard "$@" > /dev/null; }
T=$(mktemp -d); WS=$T/ws; mkdir -p "$WS/source"; q init "$WS"
git init -q "$WS/source/repo"; git -C "$WS/source/repo" checkout -q -b fix/DPT-77-thing; printf 'x\n' > "$WS/source/repo/a.ts"
git init -q "$WS/source/plain"; git -C "$WS/source/plain" checkout -q -b chore/DPT-0-tidy
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
gate() { printf '{"hook_event_name":"PreToolUse","tool_name":"Edit","tool_input":{"file_path":"%s"}}' "$1" | CLAUDE_PROJECT_DIR=$WS qboard gate; }
q --root "$WS/.workspace/board" add t X-0 --title 'another item' > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "an edit on a ticket branch with no item holding its key is refused"
ok "$(gate "$WS/source/plain/a.ts" | grep -c deny)" "0" "a DPT-0 branch is not gated"
ok "$(gate "$WS/docs/x.md" | grep -c deny)" "0" "a file outside a git tree is not gated"
rm -rf "$WS/.workspace/board"; mkdir -p "$WS/.workspace/board/t"; ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a board folder with no items gates nothing"
q init "$WS"
q --root "$WS/.workspace/board" add t DPT-77 --title x --status in-progress --owner me > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "an item at in progress opens the tree"
q --root "$WS/.workspace/board" mv DPT-77 in-review > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "an item at in review keeps it open"
q --root "$WS/.workspace/board" mv DPT-77 on-hold --reason blocked > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "an item on hold closes it"
mkdir -p "$WS/.workspace/board/artifacts/t/DPT-77/evidence"; touch "$WS/.workspace/board/artifacts/t/DPT-77/evidence/run.md"
q --root "$WS/.workspace/board" mv DPT-77 done > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "an item at done closes it again"
q --root "$WS/.workspace/board" add t epic X-1 --title y --ticket DPT-77 --status in-progress > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a ticket key field matches too"
ok "$(gate "$WS/.workspace/board/artifacts/t/epic/X-1/notes.md" | grep -c deny)" "0" "a board file is never gated"
R="$WS/.workspace/board"; A="$R/artifacts/t/DPT-77"
q --root "$R" rm t > /dev/null; rm -rf "$R/artifacts"
q --root "$R" add t DPT-77 --title x --status in-progress --owner me > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "an item with no size needs no design note"
q --root "$R" mv DPT-77 in-progress --size S > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a size S item needs no design note"
q --root "$R" mv DPT-77 in-progress --size M > /dev/null
said=$(gate "$WS/source/repo/a.ts")
ok "$(printf '%s' "$said" | grep -c deny)" "1" "a code edit for a size M item with no design note is refused"
ok "$(printf '%s' "$said" | grep -c 'artifacts/t/DPT-77/design-note.md')" "1" "the refusal names the design note's path"
ok "$(gate "$WS/source/repo/README.md" | grep -c deny)" "0" "a non-code file of a size M item is not gated by the design note"
q --root "$R" mv DPT-77 in-review > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a size M item at in review is past its build, so the design note is not asked"
q --root "$R" mv DPT-77 in-progress > /dev/null
mkdir -p "$A"; printf 'note\n' > "$A/design-note.md"
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a design note in the item folder opens the tree"
rm "$A/design-note.md"; mkdir -p "$A/evidence"; printf 'x\n' > "$A/evidence/design.md"
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "a design file under evidence/ does not count"
printf '\n' > "$A/design.md"; : > "$A/design.md"
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "an empty design file does not count"
printf 'note\n' > "$R/artifacts/t/design-note.md"
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "a design note in the topic folder does not count for a ticket"
q --root "$R" mv DPT-77 in-progress --size L > /dev/null
printf 'note\n' > "$A/design.md"
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a design.md opens a size L item's tree"
q --root "$R" add t 13 X-2 --title z --ticket DPT-78 --status in-progress --size M > /dev/null
git -C "$WS/source/repo" checkout -q -b fix/DPT-78-other
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "a size M item in a block with no design note is refused"
mkdir -p "$R/artifacts/t/13"; printf 'note\n' > "$R/artifacts/t/13/design-13.md"
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a design note in the item's block folder opens the tree"
# strict mode makes a crash exit non-zero, so a case that expects no refusal cannot pass on a broken hook
bgate() { python3.14 -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Bash","cwd":sys.argv[2],"tool_input":{"command":sys.argv[1]}}))' "$1" "${2:-$WS}" | CLAUDE_PROJECT_DIR=$WS SHELL_GATE_STRICT=1 python3.14 "$H/hooks/shell-gate.py" 2>/dev/null || touch "$T/crashed"; }
# CPU time of the gate's runs between the two: a busy machine stretches the clock's. Neither runs in a `$(…)`, which counts from zero
start() { times > "$T/t0"; }
spent_under() {
  times > "$T/t1"
  ok "$(LC_ALL=C awk -v most="$1" '{ gsub(/[ms]/, " "); t[NR] = $1 * 60 + $2 + $3 * 60 + $4 } END { print (t[4] - t[2] < most) }' "$T/t0" "$T/t1")" "1" "$2"
}
git -C "$WS/source/repo" checkout -q -b fix/DPT-79-bash
NL='
'
ok "$(bgate "cat > $WS/source/repo/b.ts <<'EOF'${NL}x${NL}EOF" | grep -c deny)" "1" "a heredoc into a code file on a ticket branch with no item is refused"
ok "$(bgate "sed -i '' 's/x/y/' a.ts" "$WS/source/repo" | grep -c deny)" "1" "a sed -i on a relative code path is refused"
ok "$(bgate "uv run python - <<'EOF'${NL}open('$WS/source/repo/b.ts', 'w').write('x')${NL}EOF" | grep -c deny)" "1" "a python write to a code file is refused"
ok "$(bgate "cat $WS/source/repo/a.ts" | grep -c deny)" "0" "a shell read is not gated"
ok "$(bgate "python3 run.py <<'EOF'${NL}open('a.ts', 'w')${NL}EOF" "$WS/source/repo" | grep -c deny)" "0" "a heredoc fed to a python script as data is no write"
ok "$(bgate "cat <<'EOF'${NL}echo x > a.ts${NL}EOF" "$WS/source/repo" | grep -c deny)" "0" "a heredoc body read by cat is no write"
for c in "python3 -s run.py <<'EOF'${NL}open('a.ts', 'w')${NL}EOF" "cat <<'X' | grep open${NL}open('a.ts', 'w')${NL}X"; do
  ok "$(bgate "$c" "$WS/source/repo" | grep -c deny)" "0" "a heredoc that a script or a filter reads as data is no write: \`$c\`"
done
for c in "grep -q bash <<EOF${NL}echo hi > a.ts${NL}EOF" "which bash <<EOF${NL}echo hi > a.ts${NL}EOF" \
  "tally exec -i pod -- bash <<EOF${NL}psql -c 'select 1' > a.ts${NL}EOF" "grep python <<EOF${NL}open('a.ts','w')${NL}EOF" \
  "cat > notes.python <<EOF${NL}open('a.ts','w')${NL}EOF"; do
  ok "$(bgate "$c" "$WS/source/repo" | grep -c deny)" "0" "a heredoc that is data for another command is no write: \`$c\`"
done
ok "$(bgate "uv run --with x python3 <<'EOF'${NL}open('a.ts', 'w').write('x')${NL}EOF" "$WS/source/repo" | grep -c deny)" "1" "a python heredoc through uv run is refused"
ok "$(bgate "sudo bash <<'EOF'${NL}echo x > a.ts${NL}EOF" "$WS/source/repo" | grep -c deny)" "1" "a shell heredoc behind a wrapper is refused"
for c in "python3 - 2>&1 <<'EOF'${NL}open('a.ts', 'w').write('x')${NL}EOF" "python3 2>/dev/null <<'EOF'${NL}open('a.ts', 'w').write('x')${NL}EOF" \
  "time uv run python - <<'EOF'${NL}open('a.ts', 'w').write('x')${NL}EOF" "sudo -n bash <<'EOF'${NL}echo x > a.ts${NL}EOF" \
  "python3 - \"\$F\" <<'EOF'${NL}open('a.ts', 'w').write('x')${NL}EOF" "bash <<< 'echo x > a.ts'" \
  "python3 - 2 <<'EOF'${NL}open('a.ts', 'w').write('x')${NL}EOF" "uv run - <<'EOF'${NL}open('a.ts', 'w').write('x')${NL}EOF" \
  "cat <<'X' | python3 -${NL}open('a.ts', 'w').write('x')${NL}X" "cat <<'X' | bash${NL}echo x > a.ts${NL}X"; do
  ok "$(bgate "$c" "$WS/source/repo" | grep -c deny)" "1" "a script heredoc behind a redirect, a wrapper, an option or an operand is refused: \`$c\`"
done
ok "$(bgate "printf x > $WS/source/repo/NOTES.md" | grep -c deny)" "1" "a shell write of a doc in a source tree is refused"
ok "$(bgate "uv run python - <<'EOF'${NL}open('public/icon.svg', 'w').write('x')${NL}EOF" "$WS/source/repo" | grep -c deny)" "1" "a python heredoc write of an image file is refused"
ok "$(bgate "sed -i '' 's/1.0.0/1.0.1/' part.toml" "$WS/source/repo" | grep -c deny)" "1" "a sed -i on a config file is refused"
ok "$(bgate "cat > caps.json <<'EOF'${NL}{}${NL}EOF" "$WS/source/repo" | grep -c deny)" "1" "a heredoc write of a json file is refused"
ok "$(bgate "npm install > install.log" "$WS/source/repo" | grep -c deny)" "0" "a command's log written into a source tree is not a source file"
ok "$(HOME=$T bgate 'echo x > ~/ws/source/repo/c.ts' | grep -c deny)" "1" "a redirect through ~ is refused"
ok "$(HOME=$T bgate "sed -i '' s/x/y/ \"\$HOME\"/ws/source/repo/a.ts" | grep -c deny)" "1" "a sed -i through \$HOME is refused"
ok "$(bgate "cat $WS/source/repo/a.ts > $T/out.ts" | grep -c deny)" "0" "a code file read beside a write outside the tree is not gated"
ok "$(bgate "git -C $WS/source/repo commit -m 'fix(x): a > b.ts'" "$WS/source/repo" | grep -c deny)" "0" "a > inside a quoted commit message is no write"
ok "$(bgate "grep tee a.ts" "$WS/source/repo" | grep -c deny)" "0" "the word tee as a grep pattern is no write"
ok "$(bgate "echo 'a=>b.ts'" "$WS/source/repo" | grep -c deny)" "0" "a > inside a quoted word with no space is no write"
for c in "grep -n '>' a.ts" "rg \">\" a.ts" "grep -rn '>' --include=*.ts ." "# map old -> new.ts${NL}ls" "ls # a -> b.ts"; do
  ok "$(bgate "$c" "$WS/source/repo" | grep -c deny)" "0" "a > in quotes or a comment is no write: \`$c\`"
done
ok "$(bgate "echo \"it's\" > a.ts; echo 'x y'" "$WS/source/repo" | grep -c deny)" "1" "a redirect after a quoted apostrophe is refused"
for c in 'foo &> a.ts' 'echo x 1> a.ts' 'echo x >| a.ts' 'echo x | tee a.log a.ts' "bash -c 'echo x > a.ts'" \
  "echo x # don't${NL}echo y > a.ts" 'echo x | sudo tee a.ts' 'echo x | timeout 5 tee a.ts' 'echo x | FOO=1 tee a.ts' \
  'echo x | sudo -u root tee a.ts' 'echo x | env -u X tee a.ts' 'echo x | timeout -s KILL 5 tee a.ts' 'echo x | nice -n 5 tee a.ts' \
  'echo a\ #b > a.ts' 'echo $# > a.ts' 'echo ${#x} > a.ts' 'echo a#b > a.ts' \
  "if true; then tee a.ts; fi" "while true; do tee a.ts; done" "! tee a.ts" 'echo x | sudo --user root tee a.ts' \
  'echo x | timeout --signal KILL 5 tee a.ts' 'echo x | setsid tee a.ts' \
  "bash <<'EOF'${NL}echo x > a.ts${NL}EOF" "sh -s <<EOF${NL}sed -i '' s/x/y/ a.ts${NL}EOF" \
  "python3 <<'EOF'${NL}open('a.ts', 'w').write('x')${NL}EOF" "python3 -u - <<EOF${NL}open('a.ts', 'w').write('x')${NL}EOF" \
  "bash -c \"python3 -c \\\"open('a.ts','w').write('x')\\\"\""; do
  ok "$(bgate "$c" "$WS/source/repo" | grep -c deny)" "1" "a code write as \`$c\` is refused"
done
q --root "$R" add t DPT-79 --title b --status in-progress --size M > /dev/null
ok "$(bgate "cat > $WS/source/repo/b.ts <<'EOF'${NL}x${NL}EOF" | grep -c deny)" "1" "a heredoc into a code file for a size M item with no design note is refused"
q --root "$R" mv DPT-79 in-progress --size S > /dev/null
said=$(bgate "cat > $WS/source/repo/b.ts <<'EOF'${NL}x${NL}EOF")
ok "$(printf '%s' "$said" | grep -c deny)" "1" "a heredoc into a source code file is refused even with its item at in progress"
ok "$(printf '%s' "$said" | grep -c 'Edit and Write')" "1" "the refusal names the Edit and Write tools"
ok "$(bgate "printf x > $WS/source/plain/c.ts" | grep -c deny)" "1" "a shell write into a source tree is refused on a branch with no ticket too"
ok "$(bgate "uv run python - <<'EOF'${NL}open('$WS/source/plain/s.css','w').write('x')${NL}EOF" | grep -c deny)" "1" "a Python write of a stylesheet in a source tree is refused"
ok "$(bgate "printf x > $T/workspace/agents/hooks/x.py" | grep -c deny)" "1" "a shell write into the shared agents folder is refused"
ok "$(bgate "printf x > $T/workspace/any/parts/p/rules/r.md" | grep -c deny)" "1" "a shell write into the parts of a workspace is refused"
mkdir -p "$T/jobs"
printf "open('source/plain/a.py', 'w').write('x')\n" > "$T/jobs/one.py"; cp "$T/jobs/one.py" "$WS/source/plain/tool.py"
printf "cd source/plain\nsed -i '' s/a/b/ a.ts\n" > "$T/jobs/one.sh"
printf "from pathlib import Path\nfor r in ('agents/parts', 'any/parts'):\n    root = Path(r)\n    for f in sorted(root.rglob('*')):\n        f.write_text(f.read_text())\n" > "$T/jobs/walk.py"
ok "$(bgate "python3 $T/jobs/walk.py" "$T/workspace" | grep -c deny)" "1" "a script file that rewrites every file under the parts is refused"
for c in "python3 $T/jobs/one.py" "uv run $T/jobs/one.py > $T/out.log 2>&1" "uv run --with x python3 -u $T/jobs/one.py arg" "chmod +x $T/jobs/one.py && $T/jobs/one.py" "bash $T/jobs/one.sh" \
  "cat > $T/jobs/new.py <<'EOF'${NL}open('source/plain/a.py', 'w').write('x')${NL}EOF${NL}python3 $T/jobs/new.py"; do
  ok "$(bgate "$c" "$WS" | grep -c deny)" "1" "a script file that writes a source file is refused: \`$c\`"
done
for s in "for f in Path('source/plain').rglob('*'):${NL}    f.write_text('x')" "for f in Path('source/plain').glob('*.md'):${NL}    f.write_text('x')" \
  "for d, _, names in os.walk('source/plain'):${NL}    for n in names:${NL}        open(os.path.join(d, n), 'w')" "for i, f in enumerate([p for p in Path('source/plain').iterdir()]):${NL}    f.write_text('x')" \
  "for f in glob.glob('source/plain/**/*.ts'):${NL}    open(f, 'w')" "for n in os.listdir('source/plain'):${NL}    open('source/plain/' + n, 'w')"; do
  ok "$(bgate "python3 - <<'EOF'${NL}$s${NL}EOF" "$WS" | grep -c deny)" "1" "a loop that writes the files of a source folder is refused: \`$s\`"
done
for s in "for f in Path('source/plain').rglob('*'):${NL}    (Path('$T/jobs') / f.name).write_text(f.read_text())" "for f in Path('source/plain').rglob('*.png'):${NL}    f.write_bytes(b'')" \
  "text = [f.read_text() for f in Path('source/plain').rglob('*')]${NL}open('$T/jobs/report.md', 'w').write(str(text))"; do
  ok "$(bgate "python3 - <<'EOF'${NL}$s${NL}EOF" "$WS" | grep -c deny)" "0" "a loop that only reads a source folder, or writes images there, passes: \`$s\`"
done
printf "import sys, tempfile\nfrom pathlib import Path\nhome = Path(tempfile.mkdtemp())\n(home / 'a.json').write_text('x')\nopen(f'{home}/b.py', 'w')\n" > "$T/jobs/temp.py"
for c in "python3 $T/jobs/temp.py" "python3 $WS/source/plain/tool.py" "cat $T/jobs/one.py" "grep -n open $T/jobs/one.sh" "python3 $T/jobs/missing.py $T/jobs"; do
  ok "$(bgate "$c" "$WS" | grep -c deny)" "0" "a tool kept in its source tree, or a script file only read, passes: \`$c\`"
done
for c in "wc -l < $T/jobs/one.py" "echo hi >> $T/jobs/one.sh" "cat >> $T/jobs/one.sh <<'EOF'${NL}echo hi${NL}EOF" "bash -n $T/jobs/one.sh" "bash -n < $T/jobs/one.sh""python3 -mpytest $T/jobs/one.py" \
  "python3 $WS/source/plain/tool.py $T/jobs/one.py" "python3 -W ignore $WS/source/plain/tool.py $T/jobs/one.py"; do
  ok "$(bgate "$c" "$WS" | grep -c deny)" "0" "a script file that is read, checked or passed on, never run, passes: \`$c\`"
done
for c in "python3 -W ignore $T/jobs/one.py" "bash -eo pipefail $T/jobs/one.sh" "python3 $T/jobs/one.py < /dev/null 2>&1" "python3 < $T/jobs/one.py" "python3 - < $T/jobs/one.py" "bash -s < $T/jobs/one.sh" "bash -s -- -n < $T/jobs/one.sh"\
  "uv run --with-requirements $T/r.txt $T/jobs/one.py"; do
  ok "$(bgate "$c" "$WS" | grep -c deny)" "1" "a script file run with options or a redirect is refused: \`$c\`"
done
for s in "for f in Path('source/plain').rglob('*'):${NL}    open(str(f), 'w')" "for f in Path('source/plain').iterdir():${NL}    open(f.as_posix(), 'w')" "for f in Path('source/plain').iterdir():${NL}    open(os.fspath(f), 'w')" \
  "with os.scandir('source/plain') as it:${NL}    for e in it:${NL}        open(e.path, 'w')" "root = 'source/plain'${NL}for n in os.listdir(root):${NL}    open(f'{root}/{n}', 'w')" \
  "for src, dst in [('/x/a.ts', 'source/plain/a.ts')]:${NL}    shutil.copy(src, dst)" "for p, t in {'source/plain/a.ts': 'x'}.items():${NL}    Path(p).write_text(t)" \
  "p = Path('/x/r.json')${NL}if a:${NL}    p = Path('source/plain/r.json')${NL}p.write_text('x')" "p = Path('/x/r.json')${NL}while a:${NL}    p.write_text('x')${NL}    p = Path('source/plain/r.json')" \
  "def fix(p):${NL}    p.write_text('x')${NL}for p in Path('source/plain').rglob('*'):${NL}    fix(p)" "def fix(root='source/plain'):${NL}    open(root + '/a.ts', 'w')${NL}fix()" \
  "for line in fileinput.input(['source/plain/a.ts'], inplace=True):${NL}    print(line)" "a = Path('source/plain')${NL}for f in list(a.glob('*.ts')) + list(a.glob('*.md')):${NL}    f.write_text('x')" \
  "a = Path('source/plain')${NL}for f in [*a.glob('*.ts'), *a.glob('*.md')]:${NL}    f.write_text('x')" "for f in set(Path('/x').glob('*')) | set(Path('source/plain').glob('*')):${NL}    f.write_text('x')" \
  "for f in itertools.chain(Path('/x').glob('*'), Path('source/plain').glob('*')):${NL}    f.write_text('x')" "def files():${NL}    return Path('source/plain').rglob('*')${NL}for f in files():${NL}    f.write_text('x')" \
  "def files(d):${NL}    for f in d.iterdir():${NL}        yield f${NL}        yield from files(f)${NL}for f in files(Path('source/plain')):${NL}    f.write_text('x')" \
  "files = []${NL}for f in Path('source/plain').rglob('*'):${NL}    files.append(f)${NL}for f in files:${NL}    f.write_text('x')" "files = []${NL}files += Path('source/plain').rglob('*')${NL}for f in files:${NL}    f.write_text('x')" \
  "for f in Path('source/plain').rglob('*'):${NL}    t = Path('/x/t')${NL}    t.write_text('x')${NL}    t.replace(f)" "p = 'source/plain'${NL}p += '/a.ts'${NL}open(p, 'w')" \
  "def full(p):${NL}    return Path(p).expanduser()${NL}src = full('/x/a.ts')${NL}full(full('source/plain/a.ts')).write_text(src.read_text())"; do
  ok "$(bgate "python3 - <<'EOF'${NL}$s${NL}EOF" "$WS" | grep -c deny)" "1" "a Python write that reaches a source file is refused: \`$s\`"
done
for s in "n = sum(len(p.read_text()) for p in Path('source/plain').rglob('*'))${NL}p = Path('$T/jobs/r.json')${NL}p.write_text(str(n))" "for f in Path('source/plain').rglob('*'):${NL}    f.read_text()${NL}f = Path('$T/jobs/r.json')${NL}f.write_text('x')" \
  "p = Path('$T/jobs/r.json')${NL}p.write_text('x')${NL}for p in Path('source/plain').rglob('*'):${NL}    p.read_text()" "for src, dst in [('source/plain/a.ts', '/x/a.ts')]:${NL}    shutil.copy(src, dst)" \
  "for n in os.listdir('source/plain'):${NL}    open('/x/out/' + n + '.json', 'w')" "for i, f in enumerate(Path('source/plain').rglob('*')):${NL}    Path(f'/x/{i}.json').write_text(f.read_text())" \
  "def full(p, root='source/plain'):${NL}    return Path(root) / p${NL}src = full('a.ts')${NL}full('a.ts', root='/x').write_text(src.read_text())" "def full(p):${NL}    return Path(p).expanduser()${NL}src = full('source/plain/a.ts')${NL}out = full(full('/x/a.ts'))${NL}out.write_text(src.read_text())" \
  "tmp = Path(tempfile.mkdtemp())${NL}for f in Path('source/plain').glob('*.md'):${NL}    (tmp / 'source/plain' / f.name).write_text(f.read_text().replace('a', 'b'))"; do
  ok "$(bgate "python3 - <<'EOF'${NL}$s${NL}EOF" "$WS" | grep -c deny)" "0" "a Python script that reads source and writes elsewhere passes: \`$s\`"
done
printf "import os\nfrom pathlib import Path\nopen(os.path.expanduser('~/workspace/agents/parts/p/a.md'), 'w')\n" > "$T/jobs/home.py"; printf "from pathlib import Path\n(Path.home() / 'workspace/agents/parts/p/a.md').write_text('x')\n" > "$T/jobs/home2.py"
for f in home home2; do ok "$(bgate "python3 $T/jobs/$f.py" "$WS" | grep -c deny)" "1" "a script file that writes a source file under the home folder is refused: $f.py"; done
git init -q "$T/fixture"; ok "$(bgate "printf x > $T/fixture/a.ts" | grep -c deny)" "0" "a shell write into a git tree outside the source folders passes"
ok "$(bgate "printf x > $WS/source/repo/NOTES.txt" | grep -c deny)" "0" "a shell write of a file that is neither code nor source text passes"
for c in "cd source/repo && echo x > a.ts" "(cd $WS/source/repo && echo x > a.ts)" "pushd source/repo; sed -i '' s/a/b/ a.ts" "echo \"\$(echo x > $WS/source/repo/a.ts)\"" 'echo `echo x > source/repo/a.ts`'; do
  ok "$(bgate "$c" "$WS" | grep -c deny)" "1" "a source write the shell reaches by \`$c\` is refused"
done
for c in 'echo x > "$PWD/a.ts"' 'echo x > $(pwd)/a.ts'; do
  ok "$(bgate "$c" "$WS/source/plain" | grep -c deny)" "1" "a source write through \`$c\` is refused"
done
ok "$(bgate "echo x > dist/out.js" "$WS/source/plain" | grep -c deny)" "0" "a build output under dist in a source tree passes"
ok "$(bgate "echo x > $WS/source/plain/node_modules/p/index.js" | grep -c deny)" "0" "a write under node_modules passes"
for c in "cd -P $WS/source/repo && echo x > a.ts" "cd source && cd repo && echo x > a.ts" "cd $WS/source/repo && echo x > \$PWD/a.ts" "cd \$PWD/source/repo && echo x > a.ts" "cd \$(pwd)/source/repo; echo x > a.ts" "echo \"\$(cd source/repo && echo y > a.ts)\"" "builtin cd source/repo && echo x > a.ts"; do
  ok "$(bgate "$c" "$WS" | grep -c deny)" "1" "a source write after \`$c\` is refused"
done
for c in "cd $WS/source/repo && git status; cd $T; echo x > out.py" "echo x > a.py; cd $WS/source/repo" "echo \"run: cd source/repo && make\" > n.txt; echo z > r.py" "cat > d.sh <<'EOF'${NL}cd $WS/source/repo${NL}EOF${NL}echo x > e.ts"; do
  ok "$(bgate "$c" "$T" | grep -c deny)" "0" "a write that lands outside the source trees passes: \`$c\`"
done
for c in "cd - && echo x > a.ts" "cd \"\$UNSET_DIR\" && echo x > a.ts" "cd $T && echo x > \$PWD/a.ts"; do
  ok "$(bgate "$c" "$WS/source/plain" | grep -c deny)" "0" "a write whose folder the hook cannot know, or knows is outside, passes: \`$c\`"
done
for c in "echo \`cd source/repo && echo y > z.ts\`" "cat <<'EOF' > n.txt && cd source/repo && echo x > a.ts${NL}body${NL}EOF"; do
  ok "$(bgate "$c" "$WS" | grep -c deny)" "1" "a source write behind a backtick or a heredoc line is refused: \`$c\`"
done
for c in "cd $WS/source/repo && echo \`cd $T && echo y > z.ts\`; echo ok" "cd $WS/source/repo && cat <<'EOF' > n.txt; cd $T; echo x > a.ts${NL}body${NL}EOF" "pushd $WS/source/repo; ls; popd; echo x > a.ts" "cd $WS/source/repo & echo x > a.ts" "cd $WS/source/repo | cat; echo x > a.ts" "cd $WS/source/repo && cd \${PWD%/*} && echo x > a.ts"; do
  ok "$(bgate "$c" "$T" | grep -c deny)" "0" "a write the shell leaves outside the source trees passes: \`$c\`"
done
for c in "sed -i '' \\${NL}  's/a/b/' $WS/source/repo/a.ts" "echo x | tee \\${NL}  $WS/source/repo/a.ts" "cd $WS/source/repo \\${NL} && sed -i s/a/b/ a.ts" "python3 -c \"${NL}open('$WS/source/repo/a.py','w').write('x')${NL}\"" "D=$WS/source/repo; echo x > \$D/a.ts" "F=$WS/source/repo/a.ts && sed -i s/a/b/ \$F"; do
  ok "$(bgate "$c" "$T" | grep -c deny)" "1" "a source write over a continued line, a quoted newline or a variable set in the same call is refused: \`$c\`"
done
for c in "gh pr create --body \"## Summary${NL}- renames a -> b.ts${NL}\"" "git commit -m \"x${NL}- map old -> new.ts\"" "awk 'BEGIN{${NL} if (a > b.ts) print}'"; do
  ok "$(bgate "$c" "$WS/source/repo" | grep -c deny)" "0" "a > on a quoted line of a message or a script is text: \`$c\`"
done
ok "$(bgate "git commit -m \"\$(cat <<'EOF'${NL}fix: a > b.ts${NL}EOF${NL})\"; echo x > $WS/source/repo/c.ts" "$T" | grep -c deny)" "1" "a heredoc inside a command substitution leaves the rest of the call checked"
ln -s "$WS/source/plain" "$T/linked"; ok "$(bgate "echo x > $T/linked/a.ts" | grep -c deny)" "1" "a write through a symlink into a source tree is refused"
mkdir -p "$T/tmp"; ln -s "$WS/source/plain" "$T/tmp/link"; ok "$(bgate "echo x > $T/tmp/link/a.ts" | grep -c deny)" "1" "a write through a symlink under a scratch folder into a source tree is refused"
ok "$(bgate "echo x > $T/tmp/a.ts" | grep -c deny)" "0" "a write to a real scratch folder passes"
ok "$(bgate "echo __HEREDOC3__ > $WS/source/plain/a.ts" | grep -c deny)" "1" "a literal heredoc tag in a command neither crashes the gate nor hides the write"
mkdir -p "$WS/source/plain/sub" "$T/okdir"; ln -s "$WS/source/plain/sub" "$T/okdir/link"
for c in "echo x > $T/okdir/link/../a.ts" "cd $T/okdir/link && echo x > ../a.ts"; do
  ok "$(bgate "$c" "$T" | grep -c deny)" "1" "a .. after a symlink resolves where the kernel writes, into the source tree: \`$c\`"
done
for c in "bash -c 'cd source/plain && echo x > a.ts'" "sh -c \"cd $WS/source/plain; sed -i s/a/b/ a.ts\"" "bash <<'EOF'${NL}cd source/plain${NL}echo x > a.ts${NL}EOF"; do
  ok "$(bgate "$c" "$WS" | grep -c deny)" "1" "a cd inside a shell string or a shell heredoc is followed: \`$c\`"
done
for c in "bash -c 'cd source/plain && echo x > \$PWD/a.ts'" "bash -c 'cd source/plain; echo x > \$(pwd)/a.ts'" "bash -c 'cd source/plain; echo x > \${PWD}/a.ts'" "cd -P $T/okdir/link/.. && echo x > a.ts"; do
  ok "$(bgate "$c" "$WS" | grep -c deny)" "1" "the folder a shell string's own cd or a physical cd reaches is the one checked: \`$c\`"
done
for c in "bash -c 'cd \$PWD/sub && echo x > a.ts'" "bash -c 'cd \${PWD}/sub; echo x > a.ts'" "python3 <<EOF${NL}open(\"\$PWD/a.py\", \"w\").write(\"x\")${NL}EOF"; do
  ok "$(bgate "$c" "$WS/source/plain" | grep -c deny)" "1" "a \$PWD in a shell string's cd or a script heredoc is the folder the call runs in: \`$c\`"
done
ok "$(bgate "cd -P -L $T/okdir/link/.. && echo x > a.ts" "$WS" | grep -c deny)" "0" "the last of cd -P and -L wins, so a logical cd out of a symlink is not read as physical"
for c in "bash <<EOF${NL}cd $T${NL}echo x > \$PWD/a.ts${NL}EOF" "bash -c \"cd $T; echo x > \$PWD/a.ts\""; do
  ok "$(bgate "$c" "$WS/source/plain" | grep -c deny)" "1" "an unquoted heredoc or a double-quoted string gets \$PWD from the outer shell, before its own cd: \`$c\`"
done
ok "$(bgate "bash <<EOF${NL}cd $WS/source/plain${NL}echo x > \$PWD/a.ts${NL}EOF" "$T" | grep -c deny)" "0" "an unquoted heredoc writing to the outer \$PWD outside a source tree passes"
ok "$(bgate "bash -c \"cd $T && echo x > '\$PWD/a.ts'\"" "$WS/source/plain" | grep -c deny)" "1" "single quotes inside a double-quoted string do not defer \$PWD to the inner shell"
ok "$(bgate "bash -c \"cd source/plain; echo x > \\\$PWD/a.ts\"" "$WS" | grep -c deny)" "1" "an escaped \\\$PWD is expanded by the inner shell, after its own cd"
ok "$(bgate 'echo x > ${PWD}in/a.ts' "$WS/source/pla" | grep -c deny)" "1" "a \${PWD} glued to the text after it keeps its own boundary"
for c in "git commit -m \"\$(cat <<'EOF'${NL}feat: x > a.ts${NL}EOF${NL})\"" "gh pr create --body \"\$(cat <<EOF${NL}renames a -> b.ts${NL}EOF${NL})\""; do
  ok "$(bgate "$c" "$WS/source/plain" | grep -c deny)" "0" "a heredoc inside a command substitution is the substitution's text, not the outer line's: \`$c\`"
done
ok "$(bgate "cd $WS/source/plain || cd $T; echo x > a.ts" "$T" | grep -c deny)" "1" "a cd after || runs only when the one before failed, so the folder stays the first cd's"
ok "$(bgate "cd $T || cd $WS/source/plain; echo x > a.ts" "$WS/source/plain" | grep -c deny)" "0" "a cd after || does not move the folder a successful cd reached"
ok "$(bgate "cd-tool || cd $WS/source/plain; echo x > a.ts" "$T" | grep -c deny)" "1" "a command named like cd before || is not a cd, so the cd after it moves the folder"
for c in "if cd $WS/source/plain || cd $T; then echo x > a.ts; fi" "command cd $WS/source/plain || cd $T; echo x > a.ts" "'cd' $WS/source/plain || cd $T; echo x > a.ts"; do
  ok "$(bgate "$c" "$T" | grep -c deny)" "1" "a cd behind a keyword or a wrapper before || keeps its folder: \`$c\`"
done
ok "$(bgate "x=\"\$(bash <<'E.F'${NL}echo x > $WS/source/plain/a.ts${NL}E.F${NL})\"" "$T" | grep -c deny)" "1" "a quoted heredoc tag with a dot inside a quoted substitution is still read"
for c in "false || cd $WS/source/plain; echo x > a.ts" "[ -d nope ] || cd $WS/source/plain; echo x > a.ts"; do
  ok "$(bgate "$c" "$T" | grep -c deny)" "1" "a cd after || a test that fails moves the folder: \`$c\`"
done
for c in "x=\"\$(bash <<'EOF'${NL}echo x > $WS/source/plain/a.ts${NL}EOF${NL})\"" "x=\"\$(python3 <<'EOF'${NL}open('$WS/source/plain/a.py', 'w').write('x')${NL}EOF${NL})\""; do
  ok "$(bgate "$c" "$T" | grep -c deny)" "1" "a quoted-tag script heredoc inside a quoted substitution is still read: \`$c\`"
done
P="--- a/a.ts${NL}+++ b/a.ts${NL}@@ -1 +1 @@${NL}-x${NL}+y${NL}"
printf '%s' "$P" > "$T/code.patch"; printf 'diff --git a/a.ts b/c.ts\nsimilarity index 100%%\ncopy from a.ts\ncopy to c.ts\n' > "$T/copy.patch"
printf 'diff --git a/e.ts b/e.ts\nnew file mode 100644\nindex 0000000..e69de29\n' > "$T/empty.patch";
printf 'diff --git a/a.ts b/c.ts\nsimilarity index 100%%\nrename from a.ts\nrename to c.ts\n' > "$T/rename.patch"
printf 'diff --git a/run.sh b/run.sh\nold mode 100644\nnew mode 100755\n' > "$T/mode.patch"
printf -- '--- a/README.txt\n+++ b/README.txt\n@@ -1,2 +1 @@\n x\n--- see notes in setup.sh\n' > "$T/notes.patch";
printf -- '--- a/guide.txt\n+++ b/guide.txt\n@@ -1,3 +1,3 @@\n --- a/src/app.ts\n +++ b/src/app.ts\n-old\n+new\n' > "$T/example.patch";
printf -- '--- a/a.ts\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n' > "$T/del.patch"; printf -- '--- /dev/null\n+++ b/n.ts\n@@ -0,0 +1 @@\n+x\n' > "$T/new.patch";printf -- '--- a/my file.ts\t\n+++ b/my file.ts\t\n@@ -0,0 +1 @@\n+y\n' > "$T/space.patch";printf -- '--- a/README.md\n+++ b/README.md\n@@ -0,0 +1 @@\n+y\n' > "$T/docs.patch"; printf x > "$T/x.ts"
mkdir -p "$T/gen2"; printf x > "$T/gen2/k.ts"
for c in "perl -pi -e 's/x/y/' a.ts" "perl -i.bak -pe 's/x/y/' a.ts" "perl -0777 -pi -e 's/x/y/' a.ts" "ruby -i -pe 'gsub(/x/, \"y\")' a.ts" "ruby -pi -e 'gsub(/x/, \"y\")' a.ts" "perl -I lib -pi -e 's/x/y/' a.ts" \
  "cp $T/x.ts b.ts" "cp $T/x.ts ." "cp -t . $T/x.ts" "install -m 644 $T/x.ts b.ts" "git apply $T/code.patch" "git apply <<'EOF'${NL}${P}EOF" "patch -p1 < $T/code.patch" "patch -p1 -i $T/code.patch" "patch a.ts $T/docs.patch" \
  "patch -p1 < $T/code.patch 2>&1" "patch -p1 --input=$T/code.patch" "patch -p1 -i$T/code.patch" "patch -o b.ts -i $T/docs.patch" \
  "timeout 30 git apply $T/code.patch" "sudo -u me cp $T/x.ts b.ts" "install -m 644 $T/gen gen.ts" \
  "cat $T/code.patch | git apply" "cat <<'EOF' | git apply${NL}${P}EOF" "git apply --stat --apply $T/code.patch" \
  "patch --fuzz 3 -p1 < $T/code.patch" "patch -g 0 -p1 < $T/code.patch" \
  "cat $T/code.patch | git apply -" "cat $T/code.patch | patch -p1 -i -" \
  "cat > $T/new.patch <<'EOF'${NL}${P}EOF${NL}git apply $T/new.patch" "cat > $T/new2.patch <<'EOF' && patch -p1 -i $T/new2.patch${NL}${P}EOF" \
  "mkdir -p src/new && cp $T/x.ts src/new" "< $T/code.patch patch -p1" "patch -Ri $T/code.patch" "git --git-dir .git apply $T/code.patch" \
  "time -p cp $T/x.ts b.ts" "echo x | time -p tee b.ts" "perl -C -pi -e 's/x/y/' a.ts" \
  "perl -lpi -e 's/x/y/' a.ts" "perl -0pi -e 's/x/y/' a.ts" "perl -0777pi -e 's/x/y/' a.ts" "perl -0x1Fpi -e 's/x/y/' a.ts" "perl -Ilib -pi -e 's/x/y/' a.ts" \
  "mkdir -p src/new/sub && cp $T/x.ts src/new" "mkdir -m 755 src/made; cp $T/x.ts src/made" \
  "mkdir -p src/{a,b} && cp $T/x.ts src/a" "cp a.ts{.bak,}" "mkdir -p src/new && cp $T/gen2/* src/new" "perl -pi -e 's/x/y/' *" "sed -i '' 's/x/y/' *" \
  "install -d src/d2 && install -m 644 $T/x.ts src/d2" "command -p cp $T/x.ts b.ts" \
  "patch lib/c.py $T/code.patch" "patch index.ts $T/code.patch" "ruby --disable gems -i -pe 'x' a.ts" "ruby -X . -i -pe 'x' a.ts" \
  "patch -x 1 -p1 < $T/code.patch" "cat $T/code.patch | git apply -p 1" "git apply --whitespace fix <<'EOF'${NL}${P}EOF" \
  "timeout 5 cat $T/code.patch | git apply" "cat $T/code.patch |${NL}  git apply" \
  "cd src ||${NL}  cd $T${NL}cp $T/x.ts b.ts" "/bin/cat $T/code.patch | patch -p1" "time -p bash <<'EOF'${NL}echo x > a.ts${NL}EOF" "git apply $T/new.patch" "git apply -R $T/del.patch" \
  "install -dm 755 src/d3 && install -m 644 $T/x.ts src/d3" "install -dv src/d4 && cp $T/x.ts src/d4" "git apply $T/space.patch" "patch -p1 < $T/space.patch" \
  "git apply $T/copy.patch" "git apply $T/empty.patch" "perl -pi -e 's/x/y/' [^z]*.ts" \
  "git apply --check <<'A' && git apply <<'B'${NL}x${NL}A${NL}${P}B" "cat > $T/n.md <<'A'; python3 - <<'B'${NL}x${NL}A${NL}open('a.py', 'w').write('x')${NL}B" \
  "cat > $T/n.md <<'A' && cat <<'B' | git apply${NL}x${NL}A${NL}${P}B" "python3 - <<'A'${NL}A = 1${NL}open('a.ts', 'w').write('x')${NL}A" \
  "n=\$((1<<4)); python3 - <<'EOF'${NL}open('a.ts', 'w').write('x')${NL}EOF" "echo 'a<<b' > $T/n.md; python3 - <<'EOF'${NL}open('a.ts', 'w').write('x')${NL}EOF" \
  "bash <<\\EOF${NL}echo x > a.ts${NL}EOF" "(cd /tmp && ls); m=\$(cat <<'EOF'${NL}note${NL}EOF)${NL}echo x > a.ts${NL}cat > $T/n.md <<'EOF'${NL}y${NL}EOF" \
  "m=\$(cat <<'EOF'${NL}note${NL}EOF) && python3 - <<'B'${NL}open('a.ts', 'w').write('x')${NL}B" "m=\$(cat <<'EOF'${NL}note${NL}EOF) && git apply <<'B'${NL}${P}B"; do
  ok "$(bgate "$c" "$WS/source/repo" | grep -c deny)" "1" "an in-place, copy or patch write into a source code file is refused: \`$c\`"
done
ok "$(bgate "cat > $T/a.md <<'A' && cat > $T/b.md <<'B'${NL}x${NL}A${NL}echo y > a.ts${NL}B" "$WS/source/repo" | grep -c deny)" "0" "a second heredoc's text on one line is text, not a write"
ok "$(bgate "cat > $T/n.md <<'A'${NL}A note${NL}echo x > a.ts${NL}A" "$WS/source/repo" | grep -c deny)" "0" "a body line that starts with the tag does not end the heredoc"
ok "$(bgate "git -C $WS/source/repo apply $T/code.patch" "$T" | grep -c deny)" "1" "a git apply run on a source tree from outside it is refused"
ok "$(bgate "patch -d $WS/source/repo -p1 < $T/code.patch" "$T" | grep -c deny)" "1" "a patch run on a source tree from outside it is refused"
mkdir -p "$T/other"; printf '%s' "$P" > "$WS/source/plain/only.patch"
ok "$(bgate "git -C $WS/source/plain apply only.patch" "$T/other" | grep -c deny)" "1" "a git apply reads a relative patch path in the folder -C names"
ok "$(HOME=$T bgate "git -C ~/ws/source/plain apply only.patch" "$T/other" | grep -c deny)" "1" "a git apply on a -C folder under ~ is refused"
for c in "git apply ~/code.patch" "patch -p1 -i ~/code.patch" "patch -p1 < ~/code.patch"; do
  ok "$(HOME=$T bgate "$c" "$WS/source/repo" | grep -c deny)" "1" "a patch path under ~ is read: \`$c\`"
done
for c in "cat \$HOME/code.patch | git apply" "cat > \$HOME/fresh.patch <<'X'${NL}${P}X${NL}git apply \$HOME/fresh.patch"; do
  ok "$(HOME=$T bgate "$c" "$WS/source/repo" | grep -c deny)" "1" "a patch a cat reads or writes through a variable is read: \`$c\`"
done
ok "$(bgate "builtin command cd source/repo; echo x > a.ts" "$WS" | grep -c deny)" "1" "a cd behind builtin and command moves the folder"
ok "$(HOME=$T bgate "command -V cd; echo x > a.ts" "$WS/source/repo" | grep -c deny)" "1" "a lookup of cd does not move the folder"
for c in "perl -pi -e 's/x/y/' ~/a.ts" "echo x > ~/a.ts" "sed -i '' s/x/y/ ~/a.ts \"\$NOPE\"" \
  "python3 -c \"import os; open(os.path.expanduser('~/a.ts'), 'w').write('x')\""; do
  ok "$(HOME=$WS/source/repo bgate "$c" "$T/other" | grep -c deny)" "1" "a source path under ~ is refused from outside the tree: \`$c\`"
done
D=$WS/source/diffed; git init -q "$D"; printf 'x\n' > "$D/d.ts"; git -C "$D" add d.ts
git -C "$D" -c user.name=t -c user.email=t@t commit -qm d; printf 'y\n' > "$D/d.ts"; printf -- '--- a/n.txt\n+++ b/n.txt\n@@ -1 +1 @@\n-a\n+b\n' > "$T/stale.patch"
for c in "git diff d.ts > $T/d.patch && git apply -R $T/d.patch" "F=d.ts && git diff \$F > $T/d2.patch && git apply -R $T/d2.patch" \
  "git diff > $T/stale.patch; git apply -R $T/stale.patch" "git show HEAD > $T/s.patch && git apply $T/s.patch"; do
  ok "$(bgate "$c" "$D" | grep -c deny)" "1" "a patch a git diff or git show writes earlier in the command is read: \`$c\`"
done
ok "$(bgate "git diff > $T/c.patch && git apply --check $T/c.patch" "$D" | grep -c deny)" "0" "a git diff patch only checked writes nothing"
printf 'y\351\n' > "$D/d.ts"
ok "$(bgate "git diff > $T/l.patch && git apply -R $T/l.patch" "$D" | grep -c deny)" "1" "a git diff that is not UTF-8 is read"
rm "$WS/source/plain/only.patch"; mkdir -p "$T/lib/three.js"
bgate "git -C" "$WS/source/repo" > /dev/null; bgate "patch -p1 -i $T/code.patch -o" "$WS/source/repo" > /dev/null
# the writer gets past its open only once the gate opens the FIFO to read
mkfifo "$T/fifo"; { : > "$T/opened"; } > "$T/fifo" & writer=$!
bgate "cat $T/fifo | grep x" "$WS/source/repo" > /dev/null
ok "$([ -e "$T/opened" ] && echo opened || echo left)" "left" "a cat of a FIFO piped on does not block the gate"
kill "$writer" 2> /dev/null; wait "$writer" 2> /dev/null; rm "$T/fifo"
R=$WS/source/repo; mkdir -p "$R/app/[id]" "$R/lib2"; printf x > "$R/app/[id]/page.tsx"; printf x > "$R/lib2/u.ts"
ok "$(bgate "perl -pi -e 's/x/y/' *" "$R/app/[id]" | grep -c deny)" "1" "a glob run inside a folder whose name holds brackets is refused"
for c in "perl -pi -e 's/x/y/' 'app/[id]'/*" "sed -i '' s/x/y/ lib2/**/*"; do
  ok "$(bgate "$c" "$R" | grep -c deny)" "1" "a glob over a bracket folder or a ** glob is refused: \`$c\`"
done
{ printf -- '--- a/pnpm-lock.yaml\n+++ b/pnpm-lock.yaml\n@@ -1 +1 @@\n-'; head -c 1100000 /dev/zero | tr '\0' x; printf '\n+y\n%s' "$P"; } > "$T/big.patch"
ok "$(bgate "git apply $T/big.patch" "$R" | grep -c deny)" "1" "a patch over 1 MB whose code file comes late is refused"
G=$T/gen-tree; git init -q "$G"; git -C "$G" checkout -q -b chore-many; for n in $(seq 800); do : > "$G/f$n.ts"; done
start; ok "$(bgate "sed -i '' s/x/y/ *.ts" "$G" | grep -c deny)" "0" "a glob over a tree outside the sources on a branch with no ticket passes"
spent_under 3 "a glob over many files of one tree is checked within the hook's time"
git -C "$G" checkout -q -b fix/DPT-90-many
ok "$(bgate "sed -i '' s/x/y/ f1*.ts" "$G" | grep -c deny)" "1" "a glob over a ticket tree with no item is refused"
L=$T/long-tree; git init -q "$L"; git -C "$L" checkout -q -b fix/DPT-91-long; long=$(printf '%0240d' 0)
for n in $(seq 9500); do : > "$L/$n$long.ts"; done
ok "$(bgate "perl -pi -e 's/a/b/' *.ts" "$L" | grep -c deny)" "1" "a glob too long for one command line over a ticket tree with no item is refused"
run=$(python3.14 -c 'import sys, tomllib; print(next(h["run"] for h in tomllib.load(open(sys.argv[1], "rb"))["hook"] if "Write" in h["matcher"]))' "$H/part.toml")
ok "$(echo '{}' | PATH=/usr/bin:/bin sh -c "$run" 2> /dev/null; echo $?)" "2" "with no qboard on the PATH the edit hook blocks the edit"
for c in "git apply $T/cod*.patch" "cat $T/cod*.patch | git apply" "patch -p1 < $T/cod*.patch" "git apply $T/{code,docs}.patch" "cp -S $T/x.ts b.ts"; do
  ok "$(bgate "$c" "$R" | grep -c deny)" "1" "a patch named by a glob or a brace, or a cp flag, is read: \`$c\`"
done
M=$WS/source/mono; for p in a b c; do mkdir -p "$M/$p/node_modules"; printf x > "$M/$p/i.ts"; done
for p in a b c; do for q in a b c; do [ $p = $q ] || ln -s "../../$q" "$M/$p/node_modules/$q"; done; done
start; ok "$(bgate "perl -pi -e 's/x/y/' **/*.ts" "$M" | grep -c deny)" "1" "a ** glob over linked workspace packages is refused"
spent_under 3 "a ** glob over linked workspace packages ends within the hook's time"
mkdir "$WS/source/links"; ln -s "$WS/source/repo" "$WS/source/links/dep"
ok "$(bgate "perl -pi -e 's/x/y/' **/*.ts" "$WS/source/links" | grep -c deny)" "0" "a ** glob does not follow linked folders"
python3.14 -c 'import sys; f = open(sys.argv[1], "wb"); f.seek(64 << 30); f.write(b"x")' "$T/blob"
start; bgate "cat $T/blob $T/blob $T/blob $T/blob > $T/joined.bin" "$R" > /dev/null; rm "$T/blob"
spent_under 2 "a cat of big files into another, read by no patch tool, is not read by the gate"
N=$WS/source/next; mkdir -p "$N/src/api" "$N/node_modules/types"; printf x > "$N/src/api/route.ts"
D=$WS/source/dotted; mkdir -p "$D/.cache"; printf x > "$D/.cache/x.ts"
M=$WS/source/many; mkdir -p "$M"; for n in $(seq 200); do : > "$M/file-with-a-long-name-$n.ts"; done
ok "$(bgate "perl -pi -e 's/x/y/' *.ts" "$M" | grep deny | wc -c | awk '{print ($1 < 2000)}')" "1" "a refusal over a glob names a few of its files, not every one"
ok "$(bgate "sed -i '' s/a/b/ a.ts ./a.ts src/../a.ts" "$WS/source/repo" | grep -o 'repo/a\.ts' | wc -l | tr -d ' ')" "1" "a refusal names a file written by several spellings once"
ok "$(bgate "perl -pi -e 's/x/y/' **/*.ts" "$D" | grep -c deny)" "0" "a ** glob does not enter a dot folder, as zsh does not"
ok "$(bgate "echo x > 'app/[slug]/page.tsx'" "$R" | grep -c deny)" "1" "a new file under a bracket folder is refused by its literal name"
mkdir -p "$WS/source/repo/web"; printf x > "$WS/source/repo/web/page.tsx"
ok "$(bgate "find . -type f -name '*.tsx' -exec sed -i '' 's/x/y/g' {} +" "$WS/source/repo" | grep -c deny)" "1" "a find that runs sed -i on each match is refused, though its quoted -name glob matches nothing where it runs"
ok "$(bgate "for c in \"x > '**/*.ts'\" \"cat > p <<EOF${NL}x${NL}EOF${NL}y\"; do echo \"\$c\"; done" "$WS" | grep -c deny)" "0" "a glob inside quoted text the shell parse cannot read is not expanded"
printf x > "$T/gen"
for c in "install -cm 644 $T/gen gen.ts" "install -pm 0644 $T/gen gen.ts" "install -h sha256 $T/gen gen.ts"; do
  ok "$(bgate "$c" "$R" | grep -c deny)" "1" "an install whose option cluster ends in a letter that takes a value is read: \`$c\`"
done
python3.14 -c 'import sys; [open(f"{sys.argv[1]}/m{i}.d.ts", "w").close() for i in range(11000)]' "$N/node_modules/types"
start; ok "$(bgate "perl -pi -e 's/x/y/' **/*.ts" "$N" | grep -c deny)" "1" "a ** glob from a root whose node_modules holds many matches is refused"
spent_under 3 "a ** glob skips node_modules, so it ends within the hook's time"
ok "$(bgate "perl -pi -e 's/x/y/' /*.ts" "$R" | grep -c deny)" "0" "a glob at the filesystem root is read there, not in the working folder"
bgate "cat $T/self.patch > $T/self.patch; git apply $T/self.patch" "$R" > /dev/null
ok "$([ -e "$T/crashed" ] && echo crashed || echo ran)" "ran" "a cat of a patch file into itself does not crash the gate"
q --root "$WS/.workspace/board" add t DPT-90 --title x --status in-progress --owner me --size M > /dev/null
S=$(for n in $(seq 20); do printf '%s ' "s$n.css"; done)
ok "$(bgate "echo x | tee $S z.ts" "$G" | grep -c 'design note')" "1" "a write of style and code files for a size M item with no design note is refused"
W=$(python3.14 -c 'print("src/x" + "{a,}" * 1100 + ".ts")'); start; d=$(bgate "cp $T/x.ts $W" "$R" | grep -c deny)
ok "$([ -e "$T/crashed" ] && echo crashed || echo ran) $d" "ran 1" "a word of many braces is refused as typed, with no crash"
spent_under 3 "a word of many braces does not stall the gate"
for c in "perl -ne 'print if /x/' a.ts" "perl -Mstrict -pe 1 a.ts" "ruby -ne 'print' a.ts" "cp a.ts $T/out.ts" "cp $T/logo.png ." "git apply --check $T/code.patch" "patch --dry-run -p1 < $T/code.patch" "git apply $T/missing.patch" "git add $T/code.patch" \
  "cp a.ts $T/out.ts 2>/dev/null" "cp a.ts $T/out.ts 2>&1" "ruby --disable-gems -ne 'print' a.ts" "install -m 644 $T/x.ts notes.txt" \
  "patch -o - -p1 < $T/code.patch" "perl -pi -e 's/x/y/' < a.ts" "cp -R $T/lib/three.js lib/" "patch -C -p1 -i $T/code.patch" "ruby -i -E utf-8 tool.rb notes.txt" \
  "cp $T/x.ts .git/hooks/pre-commit" "install -m 755 $T/x.ts bin/run" "cp a.ts backup" "perl -lne 'print' a.ts" "cp a.ts{,.bak}" \
  "git apply $T/rename.patch" "git apply $T/mode.patch" "git apply $T/notes.patch" "git apply $T/example.patch" "git apply $T/del.patch" "git apply -R $T/new.patch" \
  "patch -Cp1 -i $T/code.patch"; do
  ok "$(bgate "$c" "$WS/source/repo" | grep -c deny)" "0" "a read, a copy out, a non-code target or a patch that writes nothing passes: \`$c\`"
done
for c in "git apply $T/docs.patch" "cat $T/docs.patch | git apply"; do
  ok "$(bgate "$c" "$WS/source/repo" | grep -c deny)" "1" "a patch to a doc in a source tree is refused: \`$c\`"
done
nul=$(printf '{"hook_event_name":"PreToolUse","tool_name":"Bash","cwd":"%s","tool_input":{"command":"echo x > %s/source/plain/a\\u0000.ts"}}' "$WS" "$WS" | CLAUDE_PROJECT_DIR=$WS SHELL_GATE_STRICT=1 python3.14 "$H/hooks/shell-gate.py" 2>&1)
ok "$(printf '%s' "$nul" | grep -c deny)" "1" "a NUL in a command is dropped as the shell drops it, so the write it splits is refused"
git -C "$WS/source/repo" checkout -q -b fix/DPT-80-none
ok "$(bgate 'echo hi > x.ts' "$WS/source/repo" | grep -c deny)" "1" "a branch with no item refuses a code write"
ok "$(unset NOPE; bgate 'echo hi > $NOPE/x.ts' "$WS/source/repo" | grep -c deny)" "0" "a target in an unset variable is known only at run time, so it passes"
ok "$(printf notjson | SHELL_GATE_STRICT=1 python3.14 "$H/hooks/shell-gate.py" >/dev/null 2>&1 && echo ran || echo crashed)" "crashed" "strict mode makes a crash visible"
PY=$(command -v python3.14)
noq=$(printf '{"hook_event_name":"PreToolUse","tool_name":"Bash","cwd":"%s","tool_input":{"command":"echo hi > x.ts"}}' "$T/fixture" | PATH=/usr/bin:/bin CLAUDE_PROJECT_DIR=$WS "$PY" "$H/hooks/shell-gate.py" > /dev/null 2>&1; echo $?)
ok "$noq" "2" "with no qboard on the PATH a write the board must check is blocked, never let through"
noread=$(printf '{"hook_event_name":"PreToolUse","tool_name":"Bash","cwd":"%s","tool_input":{"command":"ls"}}' "$T/fixture" | PATH=/usr/bin:/bin CLAUDE_PROJECT_DIR=$WS "$PY" "$H/hooks/shell-gate.py" > /dev/null 2>&1; echo $?)
ok "$noread" "0" "with no qboard on the PATH a command that writes nothing still passes"
mkdir -p "$T/badq"; printf '#!/bin/sh\necho boom >&2\nexit 101\n' > "$T/badq/qboard"; chmod +x "$T/badq/qboard"
badq=$(printf '{"hook_event_name":"PreToolUse","tool_name":"Bash","cwd":"%s","tool_input":{"command":"echo hi > x.ts"}}' "$T/fixture" | PATH="$T/badq:/usr/bin:/bin" CLAUDE_PROJECT_DIR=$WS "$PY" "$H/hooks/shell-gate.py" > /dev/null 2>&1; echo $?)
ok "$badq" "2" "a qboard gate that fails with no answer blocks the write"
printf '#!/bin/sh\nprintf "\\377\\376"\n' > "$T/badq/qboard"
badq=$(printf '{"hook_event_name":"PreToolUse","tool_name":"Bash","cwd":"%s","tool_input":{"command":"echo hi > x.ts"}}' "$T/fixture" | PATH="$T/badq:/usr/bin:/bin" CLAUDE_PROJECT_DIR=$WS "$PY" "$H/hooks/shell-gate.py" > /dev/null 2>&1; echo $?)
ok "$badq" "2" "a qboard gate answer that is not text blocks the write"
ok "$([ -e "$T/crashed" ] && echo yes || echo no)" "no" "the hook never crashed on a Bash case above"
rm -rf "$T"; exit $fail
