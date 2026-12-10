#!/bin/sh
# Builds a workspace with a board and a worktree on a ticket branch, then checks the gate refuses and allows; FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/../.." && pwd); B=${B:-$H/skills/board/scripts/board.py}
T=$(mktemp -d); WS=$T/ws; mkdir -p "$WS/.workspace/board" "$WS/source"
git init -q "$WS/source/repo"; git -C "$WS/source/repo" checkout -q -b fix/DPT-77-thing; printf 'x\n' > "$WS/source/repo/a.ts"
git init -q "$WS/source/plain"; git -C "$WS/source/plain" checkout -q -b chore/DPT-0-tidy
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
gate() { printf '{"hook_event_name":"PreToolUse","tool_name":"Edit","tool_input":{"file_path":"%s"}}' "$1" | CLAUDE_PROJECT_DIR=$WS python3.14 "$H/hooks/board-gate.py"; }
python3.14 "$B" --root "$WS/.workspace/board" add t X-0 --title 'another item' > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "an edit on a ticket branch with no item holding its key is refused"
ok "$(gate "$WS/source/plain/a.ts" | grep -c deny)" "0" "a DPT-0 branch is not gated"
ok "$(gate "$WS/docs/x.md" | grep -c deny)" "0" "a file outside a git tree is not gated"
rm -rf "$WS/.workspace/board"; mkdir -p "$WS/.workspace/board/t"; ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a board folder with no database gates nothing"
python3.14 "$B" --root "$WS/.workspace/board" add t DPT-77 --title x --status in-progress --owner me > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "an item at in progress opens the tree"
python3.14 "$B" --root "$WS/.workspace/board" mv DPT-77 in-review > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "an item at in review keeps it open"
python3.14 "$B" --root "$WS/.workspace/board" mv DPT-77 on-hold --reason blocked > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "an item on hold closes it"
mkdir -p "$WS/.workspace/board/artifacts/t/DPT-77/evidence"; touch "$WS/.workspace/board/artifacts/t/DPT-77/evidence/run.md"
python3.14 "$B" --root "$WS/.workspace/board" mv DPT-77 done > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "an item at done closes it again"
python3.14 "$B" --root "$WS/.workspace/board" add t epic X-1 --title y --jira DPT-77 --status in-progress > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a jira field matches too"
ok "$(gate "$WS/.workspace/board/artifacts/t/epic/X-1/notes.md" | grep -c deny)" "0" "a board file is never gated"
R="$WS/.workspace/board"; A="$R/artifacts/t/DPT-77"
python3.14 "$B" --root "$R" rm t > /dev/null; rm -rf "$R/artifacts"
python3.14 "$B" --root "$R" add t DPT-77 --title x --status in-progress --owner me > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "an item with no size needs no design note"
python3.14 "$B" --root "$R" mv DPT-77 in-progress --size S > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a size S item needs no design note"
python3.14 "$B" --root "$R" mv DPT-77 in-progress --size M > /dev/null
said=$(gate "$WS/source/repo/a.ts")
ok "$(printf '%s' "$said" | grep -c deny)" "1" "a code edit for a size M item with no design note is refused"
ok "$(printf '%s' "$said" | grep -c 'artifacts/t/DPT-77/design-note.md')" "1" "the refusal names the design note's path"
ok "$(gate "$WS/source/repo/README.md" | grep -c deny)" "0" "a non-code file of a size M item is not gated by the design note"
python3.14 "$B" --root "$R" mv DPT-77 in-review > /dev/null
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a size M item at in review is past its build, so the design note is not asked"
python3.14 "$B" --root "$R" mv DPT-77 in-progress > /dev/null
mkdir -p "$A"; printf 'note\n' > "$A/design-note.md"
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a design note in the item folder opens the tree"
rm "$A/design-note.md"; mkdir -p "$A/evidence"; printf 'x\n' > "$A/evidence/design.md"
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "a design file under evidence/ does not count"
printf '\n' > "$A/design.md"; : > "$A/design.md"
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "an empty design file does not count"
printf 'note\n' > "$R/artifacts/t/design-note.md"
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "a design note in the topic folder does not count for a ticket"
python3.14 "$B" --root "$R" mv DPT-77 in-progress --size L > /dev/null
printf 'note\n' > "$A/design.md"
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a design.md opens a size L item's tree"
python3.14 "$B" --root "$R" add t 13 X-2 --title z --jira DPT-78 --status in-progress --size M > /dev/null
git -C "$WS/source/repo" checkout -q -b fix/DPT-78-other
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "1" "a size M item in a block with no design note is refused"
mkdir -p "$R/artifacts/t/13"; printf 'note\n' > "$R/artifacts/t/13/design-13.md"
ok "$(gate "$WS/source/repo/a.ts" | grep -c deny)" "0" "a design note in the item's block folder opens the tree"
# strict mode makes a crash exit non-zero, so a case that expects no refusal cannot pass on a broken hook
bgate() { python3.14 -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Bash","cwd":sys.argv[2],"tool_input":{"command":sys.argv[1]}}))' "$1" "${2:-$WS}" | CLAUDE_PROJECT_DIR=$WS BOARD_GATE_STRICT=1 python3.14 "$H/hooks/board-gate.py" 2>/dev/null || touch "$T/crashed"; }
git -C "$WS/source/repo" checkout -q -b fix/DPT-79-bash
NL='
'
ok "$(bgate "cat > $WS/source/repo/b.ts <<'EOF'${NL}x${NL}EOF" | grep -c deny)" "1" "a heredoc into a code file on a ticket branch with no item is refused"
ok "$(bgate "sed -i '' 's/x/y/' a.ts" "$WS/source/repo" | grep -c deny)" "1" "a sed -i on a relative code path is refused"
ok "$(bgate "uv run python - <<'EOF'${NL}open('$WS/source/repo/b.ts', 'w').write('x')${NL}EOF" | grep -c deny)" "1" "a python write to a code file is refused"
ok "$(bgate "cat $WS/source/repo/a.ts" | grep -c deny)" "0" "a shell read is not gated"
ok "$(bgate "python3 run.py <<'EOF'${NL}open('a.ts', 'w')${NL}EOF" "$WS/source/repo" | grep -c deny)" "0" "a heredoc fed to a python script as data is no write"
ok "$(bgate "cat <<'EOF'${NL}echo x > a.ts${NL}EOF" "$WS/source/repo" | grep -c deny)" "0" "a heredoc body read by cat is no write"
for c in "grep -q bash <<EOF${NL}echo hi > a.ts${NL}EOF" "which bash <<EOF${NL}echo hi > a.ts${NL}EOF" \
  "kubectl exec -i pod -- bash <<EOF${NL}psql -c 'select 1' > a.ts${NL}EOF" "grep python <<EOF${NL}open('a.ts','w')${NL}EOF" \
  "cat > notes.python <<EOF${NL}open('a.ts','w')${NL}EOF"; do
  ok "$(bgate "$c" "$WS/source/repo" | grep -c deny)" "0" "a heredoc that is data for another command is no write: \`$c\`"
done
ok "$(bgate "uv run --with x python3 <<'EOF'${NL}open('a.ts', 'w').write('x')${NL}EOF" "$WS/source/repo" | grep -c deny)" "1" "a python heredoc through uv run is refused"
ok "$(bgate "sudo bash <<'EOF'${NL}echo x > a.ts${NL}EOF" "$WS/source/repo" | grep -c deny)" "1" "a shell heredoc behind a wrapper is refused"
ok "$(bgate "printf x > $WS/source/repo/NOTES.md" | grep -c deny)" "0" "a shell write of a non-code file is not gated"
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
python3.14 "$B" --root "$R" add t DPT-79 --title b --status in-progress --size M > /dev/null
ok "$(bgate "cat > $WS/source/repo/b.ts <<'EOF'${NL}x${NL}EOF" | grep -c deny)" "1" "a heredoc into a code file for a size M item with no design note is refused"
python3.14 "$B" --root "$R" mv DPT-79 in-progress --size S > /dev/null
said=$(bgate "cat > $WS/source/repo/b.ts <<'EOF'${NL}x${NL}EOF")
ok "$(printf '%s' "$said" | grep -c deny)" "1" "a heredoc into a source code file is refused even with its item at in progress"
ok "$(printf '%s' "$said" | grep -c 'Edit and Write')" "1" "the refusal names the Edit and Write tools"
ok "$(bgate "printf x > $WS/source/plain/c.ts" | grep -c deny)" "1" "a shell write into a source tree is refused on a branch with no ticket too"
ok "$(bgate "uv run python - <<'EOF'${NL}open('$WS/source/plain/s.css','w').write('x')${NL}EOF" | grep -c deny)" "1" "a Python write of a stylesheet in a source tree is refused"
ok "$(bgate "printf x > $T/workspace/agents/hooks/x.py" | grep -c deny)" "1" "a shell write into the shared agents folder is refused"
git init -q "$T/fixture"; ok "$(bgate "printf x > $T/fixture/a.ts" | grep -c deny)" "0" "a shell write into a git tree outside the source folders passes"
ok "$(bgate "printf x > $WS/source/repo/NOTES.md" | grep -c deny)" "0" "a shell write of a non-code file in a source tree passes"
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
nul=$(printf '{"hook_event_name":"PreToolUse","tool_name":"Bash","cwd":"%s","tool_input":{"command":"echo x > %s/source/plain/a\\u0000.ts"}}' "$WS" "$WS" | CLAUDE_PROJECT_DIR=$WS BOARD_GATE_STRICT=1 python3.14 "$H/hooks/board-gate.py" 2>&1)
ok "$(printf '%s' "$nul" | grep -c deny)" "1" "a NUL in a command is dropped as the shell drops it, so the write it splits is refused"
git -C "$WS/source/repo" checkout -q -b fix/DPT-80-none
ok "$(bgate 'echo hi > x.ts' "$WS/source/repo" | grep -c deny)" "1" "a branch with no item refuses a code write"
ok "$(unset NOPE; bgate 'echo hi > $NOPE/x.ts' "$WS/source/repo" | grep -c deny)" "0" "a target in an unset variable is known only at run time, so it passes"
ok "$(printf notjson | BOARD_GATE_STRICT=1 python3.14 "$H/hooks/board-gate.py" >/dev/null 2>&1 && echo ran || echo crashed)" "crashed" "strict mode makes a crash visible"
ok "$([ -e "$T/crashed" ] && echo yes || echo no)" "no" "the hook never crashed on a Bash case above"
rm -rf "$T"; exit $fail
