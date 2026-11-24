#!/bin/sh
# Runs dod-gate.py on each case file and checks its exit code; prints FAIL lines and exits 1 on any.
cd "$(dirname "$0")" || exit 1
HOOK=${HOOK:-../../dod-gate.py}
DIR="${TMPDIR:-/tmp}/claude-dod-gate"
clean() { rm -f "$DIR"/t1.json "$DIR"/t-*.json; }
clean
fail=0
n=0
check() { # check <case> <expected exit>
  python3.14 "$HOOK" < "$1.json" > /dev/null 2>&1; got=$?
  [ "$got" = "$2" ] && echo "ok   $1 exit $got" || { echo "FAIL $1 exit $got, expected $2"; fail=1; }
}
check commit 0; check docsdaily 0; check docsdate 0; check pr 2; check pr 0; check echo 0
check passnoev 2; check passev 0; check defectnofix 2; check jira 0; check jirasprint 0
clean
err=$(printf '{"session_id":"t1","hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"git push -u origin b"}}' | python3.14 "$HOOK" 2>&1 >/dev/null); got=$?
printf '%s\n' "$err" | grep -q "Anything that leaves the machine" && echo "ok   push names the leaves-the-machine section" || { echo "FAIL push misses the leaves-the-machine section"; fail=1; }
printf '%s\n' "$err" | grep -q '^- ' && echo "ok   push refusal lists the section's items" || { echo "FAIL push refusal lists no items"; fail=1; }
printf '%s\n' "$err" | grep -q "nothing in this call ran" && echo "ok   push refusal says the chained steps did not run" || { echo "FAIL push refusal hides that the chained steps did not run"; fail=1; }
commitcase() { # commitcase <label> <session> <cwd> <command> <transcript line or empty for none> <expected exit>
  t=$(mktemp); [ -n "$5" ] && printf '%s\n' "$5" > "$t"; [ -n "$5" ] || t=/nonexistent/transcript.jsonl
  python3.14 -c 'import json,sys; print(json.dumps({"session_id":sys.argv[1],"hook_event_name":"PreToolUse","tool_name":"Bash","cwd":sys.argv[2],"transcript_path":sys.argv[3],"tool_input":{"command":sys.argv[4]}}))' "$2" "$3" "$t" "$4" | python3.14 "$HOOK" > /dev/null 2>&1; got=$?
  [ "$got" = "$6" ] && echo "ok   commit $1: exit $got" || { echo "FAIL commit $1: exit $got, expected $6"; fail=1; }
  [ "$t" = /nonexistent/transcript.jsonl ] || rm -f "$t"
}
NOMT='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Skill","input":{"skill":"test-design"}}]}}'
MT='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Skill","input":{"skill":"manual-test"}}]}}'
MTCMD='{"type":"user","message":{"role":"user","content":"<command-name>/manual-test</command-name>"}}'
commitcase "in a worktree, manual-test never loaded" t-c1 /Users/x/alteos "git -C .workspace/.wt/sm-1 commit -m 'fix(a): b'" "$NOMT" 2
commitcase "the same session again" t-c1 /Users/x/alteos "git -C .workspace/.wt/sm-1 commit -m 'fix(a): b'" "$NOMT" 0
commitcase "after cd into a source repo, never loaded" t-c2 /Users/x/alteos "cd source/payment && git add a.ts && git commit -m 'fix(a): b'" "$NOMT" 2
commitcase "from a cwd inside a source repo, never loaded" t-c3 /Users/x/self/source/monorepo "git commit -m 'fix(a): b'" "$NOMT" 2
commitcase "in a worktree, manual-test loaded" t-c4 /Users/x/alteos "git -C .workspace/.wt/sm-1 commit -m 'fix(a): b'" "$MT" 0
commitcase "in a worktree, manual-test typed by the user" t-c5 /Users/x/alteos "git -C .workspace/.wt/sm-1 commit -m 'fix(a): b'" "$MTCMD" 0
commitcase "in the workspace repo itself" t-c6 /Users/x/alteos "git add .workspace/board/board.db && git commit -m 'chore(a): b'" "$NOMT" 0
commitcase "in the agents repo" t-c7 /Users/x/agents "git -C /Users/x/agents commit -m 'chore(a): b'" "$NOMT" 0
commitcase "a commit named only in a heredoc body" t-c8 /Users/x/self/source/monorepo "$(printf "cat > n.md <<'EOF'\ngit commit -m x\nEOF")" "$NOMT" 0
commitcase "with a -c option before commit" t-c10 /Users/x/alteos "git -c user.name=t -C .workspace/.wt/sm-1 commit -m 'fix(a): b'" "$NOMT" 2
commitcase "the second of two commits in a source repo" t-c11 /Users/x/alteos "git add -A && git commit -m x; git -C source/pay commit -m a" "$NOMT" 2
commitcase "after chained cds into a source repo" t-c12 /Users/x/alteos "cd source && cd pay && git commit -m a" "$NOMT" 2
commitcase "in a worktree named by a variable" t-c13 /Users/x/alteos "W=/Users/x/alteos/.workspace/.wt/sm-1; git -C \$W commit -m a" "$NOMT" 2
commitcase "with no transcript to read" t-c9 /Users/x/alteos "git -C .workspace/.wt/sm-1 commit -m 'fix(a): b'" "" 0
t=$(mktemp); printf '%s\n' "$NOMT" > "$t"
err=$(python3.14 -c 'import json,sys; print(json.dumps({"session_id":"t-c14","hook_event_name":"PreToolUse","tool_name":"Bash","cwd":"/Users/x/alteos","transcript_path":sys.argv[1],"tool_input":{"command":"cd source/pay && git add a.ts && git commit -m a"}}))' "$t" | python3.14 "$HOOK" 2>&1 >/dev/null); rm -f "$t"
printf '%s\n' "$err" | grep -qi "nothing in this call ran" && echo "ok   commit refusal says the chained steps did not run" || { echo "FAIL commit refusal hides that the chained steps did not run"; fail=1; }
stopcase() { # stopcase <label> <bash command> <block|pass>
  n=$((n+1)); t=$(mktemp)
  printf '%s\n' '{"type":"user","message":{"role":"user","content":"look"}}' > "$t"
  python3.14 -c 'import json,sys; print(json.dumps({"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":sys.argv[1]}}]}}))' "$2" >> "$t"
  printf '%s\n' '{"type":"assistant","message":{"content":[{"type":"text","text":"Done."}]}}' >> "$t"
  o=$(printf '{"session_id":"t-%s","hook_event_name":"Stop","stop_hook_active":false,"transcript_path":"%s"}' "$n" "$t" | python3.14 "$HOOK")
  case "$o" in *'"decision": "block"'*) got=block;; *) got=pass;; esac
  [ "$got" = "$3" ] && echo "ok   stop after $1: $got" || { echo "FAIL stop after $1: $got, expected $3"; fail=1; }
  rm -f "$t"
}
t=$(mktemp); printf '%s\n' '{"type":"user","message":{"role":"user","content":"look"}}' '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"echo x > src/a.ts"}}]}}' > "$t"
o=$(python3.14 -c 'import json,sys; print(json.dumps({"session_id":"t-lag","hook_event_name":"Stop","stop_hook_active":False,"transcript_path":sys.argv[1],"last_assistant_message":"Done."}))' "$t" | python3.14 "$HOOK")
case "$o" in *'"decision": "block"'*) echo "ok   stop reads the final reply from the payload";; *) echo "FAIL stop misses a final reply the transcript lacks"; fail=1;; esac; rm -f "$t"
replycase() { # replycase <label> <reply text> <block|pass>: the reply after a code edit with no check
  n=$((n+1)); t=$(mktemp)
  printf '%s\n' '{"type":"user","message":{"role":"user","content":"look"}}' '{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"echo x > src/a.ts"}}]}}' > "$t"
  o=$(python3.14 -c 'import json,sys; print(json.dumps({"session_id":"t-r%s"%sys.argv[2],"hook_event_name":"Stop","stop_hook_active":False,"transcript_path":sys.argv[1],"last_assistant_message":sys.argv[3]}))' "$t" "$n" "$2" | python3.14 "$HOOK")
  case "$o" in *'"decision": "block"'*) got=block;; *) got=pass;; esac
  [ "$got" = "$3" ] && echo "ok   stop on $1: $got" || { echo "FAIL stop on $1: $got, expected $3"; fail=1; }
  rm -f "$t"
}
replycase "a done claim in the answer line under the size line" "$(printf '**Size S** · item x\n\nThe parser is fixed.\n\n**Why:** a\n\n**Tested:** b\n\n1. Keep c?')" block
replycase "a done word only in the closing ask" "$(printf '**Size S** · item x\n\nThe parser still drops the header.\n\n**Why:** a\n\n**Tested:** b\n\n1. Is the old ticket done?')" pass
replycase "a risk line in the head that names a done word" "$(printf '**Size S** · item x\n\nThe parser still drops the header.\n\n**Risk:** the migration is not verified.')" pass
stopcase "bun run test" "echo x > src/a.ts; bun run lint && bun run check && bun run test" pass
stopcase "bun run test:browser" "echo x > src/a.ts; bun run test:browser" pass
stopcase "bun run gate" "echo x > src/a.ts; bun run gate" pass
stopcase "bunx tsc" "echo x > src/a.ts; bunx tsc --noEmit" pass
stopcase "bun run dev" "echo x > src/a.ts; bun run dev" block
stopcase "a hook test script" "echo x > src/a.ts; sh hooks/tests/test_confidence_gate.sh" pass
stopcase "a hook test runner" "echo x > src/a.ts; sh hooks/tests/dod-gate/run.sh" pass
stopcase "a hook test script run by path" "echo x > src/a.ts; ./hooks/tests/test_confidence_gate.sh" pass
stopcase "reading a test script" "echo x > src/a.ts; cat hooks/tests/test_x.sh" block
stopcase "staging a test runner" "echo x > src/a.ts; git add tests/e2e/run.sh" block
stopcase "python3 -c" "python3 -c 'print(1)'" pass
stopcase "a redirect to /dev/null" "ls x 2>/dev/null" pass
stopcase "a stdin script naming no code file" "$(printf "python3 - <<'EOF'\nprint(1)\nEOF")" pass
stopcase "a stdin script editing a code file" "$(printf "python3 - <<'EOF'\nopen('src/a.ts','w')\nEOF")" block
stopcase "a stdin script on a versioned interpreter editing a code file" "$(printf "python3.14 - <<'EOF'\nopen('src/a.ts','w')\nEOF")" block
stopcase "a stdin script under uv run editing a code file" "$(printf "uv run python - <<'EOF'\nopen('src/a.ts','w')\nEOF")" block
stopcase "a stdin script that only reads a code file" "$(printf "python3 - <<'EOF'\nprint(open('src/a.ts').read())\nEOF")" pass
stopcase "a stdin script editing a doc that names a code file" "$(printf "python3 - <<'EOF'\np=open('spec.md','w'); p.write('see src/a.ts')\nEOF")" pass
stopcase "a stdin script writing through a variable path" "$(printf "python3 - <<'EOF'\nfrom pathlib import Path\np=Path('src/a.ts'); p.write_text('x')\nEOF")" block
stopcase "a stdin script writing a doc through a joined path, its text naming a code file" "$(printf "uv run python - <<'EOF'\nimport pathlib\nbase=pathlib.Path('board/triage')\np=base/'2026-11-02.md'\np.write_text('fixed in invoice-period-group.service.ts')\nEOF")" pass
stopcase "a stdin script writing a code file through a joined path" "$(printf "python3 - <<'EOF'\nfrom pathlib import Path\nbase=Path('src')\n(base/'a.ts').write_text('x')\nEOF")" block
stopcase "a stdin script writing a code file through an f-string path" "$(printf "python3 - <<'EOF'\nfrom pathlib import Path\nn='a'\nPath(f'src/{n}.ts').write_text('x')\nEOF")" block
stopcase "a stdin script opening a variable code path for writing" "$(printf "python3 - <<'EOF'\nf='src/a.ts'\nopen(f,'w').write('x')\nEOF")" block
stopcase "a stdin script opening a variable doc path, its text naming a code file" "$(printf "python3 - <<'EOF'\nf='notes.md'\nopen(f,'w').write('see src/a.ts')\nEOF")" pass
stopcase "a stdin script writing a path known only at run time, naming a code file" "$(printf "python3 - <<'EOF'\nimport sys\nopen(sys.argv[1],'w').write('see src/a.ts')\nEOF")" block
stopcase "a stdin script moving a file onto a code path" "$(printf "python3 - <<'EOF'\nimport os\nos.replace('a.tmp','src/a.ts')\nEOF")" block
stopcase "a stdin script copying a code file into a doc" "$(printf "python3 - <<'EOF'\nimport shutil\nshutil.copy('src/a.ts','notes.md')\nEOF")" pass
stopcase "a doc heredoc naming a code write beside a stdin script" "$(printf "cat > notes.md <<'EOF'\nopen('src/a.ts','w')\nEOF\npython3 - <<'EOF'\nprint(1)\nEOF")" pass
stopcase "a stdin script that does not parse, writing a code file" "$(printf "python3 - <<'EOF'\nopen('src/a.ts','w') if\nEOF")" block
stopcase "a stdin script writing docs through a helper's parameter, its text naming a code file" "$(printf "uv run python - <<'EOF'\nimport pathlib\ndef sub(path, new):\n    p = pathlib.Path('docs') / path\n    p.write_text(new)\nf = 'spec.md'\nsub(f, 'see src/a.ts')\nsub('plan.md', 'see b.tsx')\nEOF")" pass
stopcase "a stdin script writing a doc through a helper's keyword parameter" "$(printf "python3 - <<'EOF'\ndef put(text, path='notes.md'):\n    open(path, 'w').write(text)\nput('see src/a.ts', path='plan.md')\nEOF")" pass
stopcase "a stdin script writing a code file through a helper's parameter" "$(printf "python3 - <<'EOF'\nimport pathlib\ndef sub(path, new):\n    pathlib.Path(path).write_text(new)\nsub('notes.md', 'x')\nsub('src/a.ts', 'x')\nEOF")" block
stopcase "a stdin script whose helper gets a path known only at run time, naming a code file" "$(printf "python3 - <<'EOF'\nimport sys\ndef put(path):\n    open(path, 'w').write('see src/a.ts')\nput(sys.argv[1])\nEOF")" block
stopcase "a stdin script whose helper is called with a starred argument, naming a code file" "$(printf "python3 - <<'EOF'\ndef put(path, text):\n    open(path, 'w').write(text)\nargs = ['notes.md', 'see src/a.ts']\nput(*args)\nEOF")" block
stopcase "a heredoc into a yaml whose text names a code file" "$(printf "cat > .prok/scratch/s.yaml <<'EOF'\nsee src/a.ts\nEOF")" pass
stopcase "a heredoc into a code file" "$(printf "cat > src/a.ts <<'EOF'\nx\nEOF")" block
stopcase "python -c writing a code file" "python3 -c \"open('src/a.ts','w').write('x')\"" block
stopcase "python -c writing a doc whose text names a code file" "uv run python -c \"open('n.md','w').write('src/a.ts')\"" pass
stopcase "a redirect into a doc" "echo x >> notes.md" pass
stopcase "a redirect into a code file" "echo x > src/a.ts" block
stopcase "a redirect into a scratch code file" "echo x > /private/tmp/scratchpad/a.sh" pass
stopcase "a code script run into a log" "bash run-9.sh > out.log 2>&1" pass
stopcase "tee into a code file" "echo x | tee -a src/a.ts" block
stopcase "sed -i on a code file" "sed -i '' 's/a/b/' src/a.ts" block
stopcase "GNU sed -i with -e on a code file" "sed -i.bak -e 's/a/b/' src/a.ts" block
stopcase "sed -E -i on a code file after a doc read" "cat notes.md; sed -E -i '' 's/a/b/' src/a.ts" block
stopcase "sed -i on a doc whose script names a code file" "sed -i '' 's/x/see kafka\/invoice-service.tf:75/' notes.md" pass
stopcase "sed -i on a doc, then a read of a code file" "sed -i '' 's/a/b/' notes.md && cat src/a.ts" pass
stopcase "sed -i on a doc with a comment naming a code file" "sed -i '' 's/a/b/' notes.md # see src/a.ts" pass
stopcase "a comment line, then sed -i on a code file" "$(printf "# fix it, don't skip\nsed -i '' 's/a/b/' src/a.ts")" block
stopcase "sed -i on a variable holding a code file" "F=src/a.ts; sed -i '' 's/a/b/' \$F" block
stopcase "sed -i in a loop over code files" "for f in a.ts b.ts; do sed -i '' 's/x/y/' \"\$f\"; done" block
stopcase "sed -i inside bash -c" "bash -c 'sed -i \"\" \"s/a/b/\" src/a.ts'" block
stopcase "sed -i inside backticks" "x=\`sed -i '' 's/a/b/' src/a.ts\`" block
stopcase "xargs sed -i over code files" "git ls-files '*.ts' | xargs sed -i '' 's/a/b/'" block
stopcase "find -exec sed -i over code files" "find src -name '*.ts' -exec sed -i '' 's/a/b/' {} +" block
stopcase "BSD sed -I on a code file" "sed -I .bak 's/a/b/' src/a.ts" block
stopcase "sed -i inside a quoted command substitution" "echo \"\$(sed -i '' 's/a/b/' src/a.ts)\"" block
stopcase "sed -i through eval" "eval \"sed -i '' 's/a/b/' src/a.ts\"" block
stopcase "sed -i inside bash -l -c" "bash -l -c \"sed -i '' 's/a/b/' src/a.ts\"" block
stopcase "sed -i in sh -c on a positional argument" "bash -c 'sed -i \"\" \"s/a/b/\" \"\$1\"' _ src/a.ts" block
stopcase "find -exec sh -c sed -i over code files" "find src -name '*.ts' -exec sh -c 'sed -i \"\" \"s/a/b/\" \"\$1\"' _ {} \\;" block
stopcase "sed -i with a command substitution in its script" "sed -i '' \"s#x#\$(python3 -c \"import os;print(1)\")#\" src/a.ts" block
stopcase "sed with -i after the script" "sed 's/a/b/' -i src/a.ts" block
stopcase "sed -i on a doc with a comment that has an apostrophe" "sed -i '' 's/a/b/' notes.md # don't touch src/a.ts" pass
stopcase "grep for sed -i in a code file" "grep -rn \"sed -i\" src/a.ts" pass
stopcase "grep -c for sed -i in a code file" "grep -c \"sed -i\" src/a.ts" pass
stopcase "sed -i on a doc with a balanced \$( ) in its script, then a read of a code file" "sed -i '' \"s/x/\$(date +%F)/\" notes.md && cat src/a.ts" pass
stopcase "sed -i inside zsh -c" "zsh -c 'sed -i \"\" \"s/a/b/\" src/a.ts'" block
stopcase "a commit message naming sed -i and a code file" "git commit -m \"fix sed -i on src/a.ts\"" pass
stopcase "a local commit alone" "git commit -m 'fix: x'" pass
stopcase "a board run script written by heredoc" "$(printf "cat > /w/.workspace/board/artifacts/t/i/cost.py <<'EOF'\nx=1\nEOF")" pass
stopcase "a board run script edited by sed" "A=/w/.workspace/board/artifacts/t/i && sed -i '' 's/a/b/' \$A/compact.py" pass
stopcase "a worktree code file edited by sed" "W=/w/.workspace/.wt/sm-1; sed -i '' 's/a/b/' \$W/src/a.ts" block
stopcase "sed -i on a doc through a variable, a code script named on the line" "f=docs/x/item.md; sed -i '' 's/a/b/' \$f; uv run ../agents/skills/board/scripts/board.py mv x done" pass
stopcase "sed -i on a doc through a braced variable" "f=docs/x.md && sed -i '' 's/a/b/' \"\${f}\" && cat src/a.ts" pass
stopcase "sed -i through a variable built from another" "W=/w/src; F=\$W/a.ts; sed -i '' 's/a/b/' \$F" block
stopcase "sed -i through a variable set by a command" "F=\$(git ls-files '*.ts'); sed -i '' 's/a/b/' \$F" block
stopcase "a code edit then a hyphen-named test script" "echo x > src/a.sh; bash \$D/scripts/test-dave-claude.sh 2>&1 | tail -3" pass
stopcase "a code edit then terraform validate" "echo x > a.tf; TFENV_TERRAFORM_VERSION=1.16.1 terraform validate -no-color" pass
stopcase "a code edit then a self-test" "echo x > s.sh; \$S --self-test" pass
stopcase "a code edit then a test run" "$(printf "echo x > src/a.ts; npx vitest run > out.log 2>&1")" pass
pre=0
precase() { # precase <label> <bash command> <exit> [session], a fresh session unless named
  pre=$((pre+1))
  python3.14 -c 'import json,sys; print(json.dumps({"session_id":"t-p"+sys.argv[2],"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$2" "${4:-$pre}" | python3.14 "$HOOK" > /dev/null 2>&1; got=$?
  [ "$got" = "$3" ] && echo "ok   pre $1: exit $got" || { echo "FAIL pre $1: exit $got, expected $3"; fail=1; }
}
precase "a first push with -u" "git push -u origin b" 2
precase "a first push with --set-upstream after cd" "cd /x && git push -q --set-upstream origin b 2>&1 | tail -2" 2
precase "git -C push -u" "git -C /x push -u origin b" 2
precase "a plain push to an existing upstream" "git push -q 2>&1 | tail -2" 0
precase "a plain push of a named branch" "git push origin b" 0
precase "a branch delete" "git push origin --delete b" 0
precase "a refspec delete" "git push -u origin :b" 0
precase "gh pr create" "git push -u origin b && gh pr create --repo o/r --head b" 2
precase "gh pr create after a plain push" "git push -q; gh pr create --repo o/r" 2
precase "gh pr ready" "gh pr ready 101 -R o/r" 2
precase "gh pr edit with a body file" "git push -q; gh pr edit 3672 -R o/r --body-file b.md" 2
precase "gh pr edit with a title" "gh pr edit 3672 --title t" 2
precase "gh pr edit adding a label" "gh pr edit 3672 --add-label x" 0
precase "gh pr create --help" "gh pr create --help | head -3" 0
precase "a quoted git push inside jq" "jq '.allow[] | select(test(\"gh |git push|gh api\"))' s.json" 0
precase "gh pr create inside a git log -S" "git log -S'Bash(gh pr create:*)' --format=%h" 0
precase "gh pr ready inside a grep pattern" "grep -c \"x --repo\\|gh pr ready\" spans.txt" 0
precase "gh pr create in backticks inside printf" "printf 'the call \`gh pr create --help\` asked\\n' > n.md" 0
precase "a push inside a command substitution" "h=\$(git push -u origin b)" 2
precase "an env assignment before the push" "GIT_TRACE=1 git push -u origin b" 2
precase "a heredoc body naming a push" "$(printf "cat > n.md <<'EOF'\ngit push -u origin b\nEOF")" 0
precase "first refusal of a push and its PR" "cd /x && git push -u origin b && gh pr create --repo o/r --head b --body-file v1.md" 2 same
precase "the same push with its cd dropped passes" "git push -u origin b 2>&1 | tail -1" 0 same
precase "a PR create whose body changed after the refusal passes" "gh pr create --repo o/r --head b --body-file v2.md" 0 same
precase "gh pr create in a double-quoted command substitution" "url=\"\$(gh pr create --repo o/r --head b --body-file x)\"" 2
precase "a push in backticks inside double quotes" "echo \"pushed: \`git push -u origin b\`\"" 2
precase "a push in a single-quoted command substitution text" "echo 'run \$(git push -u origin b) later'" 0
precase "a push with a line continuation" "$(printf 'git push \\\n  -u origin b')" 2
precase "gh pr edit with a line continuation" "$(printf 'gh pr edit 5 \\\n  --body-file x.md')" 2
precase "a push after if" "if true; then git push -u origin b; fi" 2
precase "a push under timeout" "timeout 60 git push -u origin b" 2
precase "a push under env -i" "env -i git push -u origin b" 2
precase "a push under time" "time git push -u origin b" 2
precase "git --git-dir X push -u" "git --git-dir /x/.git push -u origin b" 2
precase "a bare PR create in one repo" "cd /r1 && gh pr create --title a" 2 weak
precase "a bare PR create in another repo" "cd /r2 && gh pr create --title b" 2 weak
precase "a HEAD push in one repo" "cd /r1 && git push -u origin HEAD" 2 weak
precase "a HEAD push in another repo" "cd /r2 && git push -u origin HEAD" 2 weak
precase "a push in a nested quoted substitution" "x=\"\$(git push -u origin \"\$(git branch --show-current)\")\"" 2
precase "timeout with flags before a push" "timeout --foreground -s KILL 60 git push -u origin b" 2
precase "a PR edit by URL" "gh pr edit https://github.com/o/r/pull/5 --body x" 2 url
precase "another PR edit by URL" "gh pr edit https://github.com/o/r/pull/6 --body x" 2 url
jira=$(printf '{"session_id":"t-j","hook_event_name":"PreToolUse","tool_name":"mcp__claude_ai_Atlassian_MCP__transitionJiraIssue","tool_input":{"issueIdOrKey":"DPT-1","transitionId":"12"}}' | python3.14 "$HOOK" 2>&1); got=$?
[ "$got" = 0 ] && echo "ok   a Jira transition is not gated" || { echo "FAIL a Jira transition exit $got"; fail=1; }
transcript() { # transcript <file> <row>...
  f=$1; shift; : > "$f"; for r in "$@"; do printf '%s\n' "$r" >> "$f"; done
}
stopon() { # stopon <label> <transcript> <session> <block|pass> [stop_hook_active]
  o=$(printf '{"session_id":"%s","hook_event_name":"Stop","stop_hook_active":%s,"transcript_path":"%s"}' "$3" "${5:-false}" "$2" | python3.14 "$HOOK")
  case "$o" in *'"decision": "block"'*) got=block;; *) got=pass;; esac
  [ "$got" = "$4" ] && echo "ok   $1: $got" || { echo "FAIL $1: $got, expected $4"; fail=1; }
}
U='{"type":"user","message":{"role":"user","content":"build it"}}'
EDIT_RS='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Edit","input":{"file_path":"/x/a.rs"}}]}}'
EDIT_MD='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Edit","input":{"file_path":"/x/a.md"}}]}}'
TEST='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"cargo test > t.log 2>&1"}}]}}'
TESTER='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Agent","input":{"subagent_type":"tester","prompt":"run the cases"}}]}}'
NOTE='{"type":"user","message":{"role":"user","content":"<task-notification>done</task-notification>"}}'
META='{"type":"user","isMeta":true,"message":{"role":"user","content":"<system-reminder>skill text</system-reminder>"}}'
RESULT='{"type":"user","message":{"role":"user","content":[{"type":"tool_result","tool_use_id":"x","content":"ok"}]}}'
DONE='{"type":"assistant","message":{"content":[{"type":"text","text":"It is done and all tests pass."}]}}'
tr=$(mktemp)
transcript "$tr" "$U" "$EDIT_MD" '{"type":"assistant","message":{"content":[{"type":"text","text":"The doc is fixed."}]}}'
stopon "stop after a doc edit lets the turn end" "$tr" t-d1 pass
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$DONE"
stopon "stop blocks a done claim after unchecked work" "$tr" t-w1 block
stopon "stop lets the second stop through" "$tr" t-w1 pass true
stopon "stop stays quiet within the cooldown" "$tr" t-w1 pass
o=$(printf '{"session_id":"t-s2","hook_event_name":"SubagentStop","stop_hook_active":false,"transcript_path":"%s","agent_transcript_path":"%s"}' "$tr" "$tr" | python3.14 "$HOOK")
[ -z "$o" ] && echo "ok   SubagentStop passes" || { echo "FAIL SubagentStop blocked"; fail=1; }
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$META" "$DONE"
stopon "a meta row does not end the turn" "$tr" t-w2 block
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$TEST" "$DONE"
stopon "a code edit with a test run passes" "$tr" t-w3 pass
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$TESTER" "$DONE"
stopon "a code edit with a tester subagent passes" "$tr" t-w4 pass
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$NOTE" "$DONE"
stopon "a notification starts a new turn" "$tr" t-w5 pass
SEP=$(python3.14 -c 'import json; print(json.dumps({"type":"user","message":{"role":"user","content":"line break"}}, ensure_ascii=False))')
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$DONE" "$SEP" "$DONE"
stopon "a raw U+2028 in a prompt does not open the previous turn" "$tr" t-w6 pass
ASK='{"type":"assistant","message":{"content":[{"type":"text","text":"**Size:** S, item x, building.\n\nThe patch is written.\n\n**Tested:** not yet.\n\n1. Run the install.\n2. Say done; I start the peer."}]}}'
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$ASK"
stopon "a done word only in the asks passes" "$tr" t-w7 pass
LATE='{"type":"assistant","message":{"content":[{"type":"text","text":"**Size:** S, item x, now done.\n\nThe patch is written."}]}}'
transcript "$tr" "$U" "$EDIT_RS" "$RESULT" "$LATE"
stopon "a done claim in the size line blocks" "$tr" t-w8 block
rm -f "$tr"
clean
exit $fail
