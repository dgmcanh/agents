#!/bin/sh
# Feeds Bash calls to the git guard and checks what it refuses, asks about and lets through; FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/../.." && pwd)
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
call() { python3.14 -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":sys.argv[1]}}))' "$1"; }
code() { call "$1" | python3.14 "$H/hooks/git-guard.py" >/dev/null 2>&1; echo $?; }
err() { call "$1" | python3.14 "$H/hooks/git-guard.py" 2>&1 >/dev/null; }
T='Co-Authored-By: Claude <noreply@anthropic.com>'
ok "$(code "git commit -m \"fix(scope): one line\" -m \"$T\"")" 0 "a summary line plus a trailer passes"
ok "$(code "git commit -qm \"chore(board): note\" -m \"$T\"")" 0 "the message after a combined short flag, -qm, is the message"
ok "$(code "git commit -qam \"chore(board): note\" -m \"$T\"")" 0 "the message after -qam is the message"
ok "$(code "git commit -am \"fix(x): y\"")" 0 "-am with a summary line passes"
ok "$(code "git commit -qm \"Remove the topic\" -m \"$T\"")" 2 "a header that is not Conventional Commits is refused after -qm too"
ok "$(err "git commit -qm \"Remove the topic\" -m \"$T\"" | grep -c 'the header `Remove the topic`')" 1 "the refusal names the header, not the trailer"
ok "$(code "git commit -m \"feat(x): y\" -m \"A body paragraph.\"")" 2 "a body paragraph is refused"
ok "$(err "git commit -m \"feat(x): y\" -m \"A body paragraph.\"" | grep -ci 'nothing in this call ran')" 1 "the refusal says the chained steps did not run"
ok "$(code "git commit -m \"feat(x): $(printf 'a%.0s' $(seq 1 101))\"")" 2 "a header over 100 characters is refused"
ok "$(code "git commit -F - <<'MSG'
fix(x): y

$T
MSG")" 0 "a heredoc message with a trailer passes"
LONG="fix(configuration): bump product-configuration to 9.19.0 to drop the Reviso product name limit [DPT-4879]"
ok "$(code "git commit -q -m \"$LONG

$T\"")" 2 "a header over 100 characters in a -m message across lines is refused"
ok "$(code "git commit -q -m \"$LONG\" -m \"\$T\"")" 2 "a literal header is judged when the trailer comes from a shell variable"
ok "$(code "git commit -q -m \"docs: \$(date '+%Y-%m-%d %H:%M')\" -m \"$T\"")" 0 "a header built by the shell is not judged"
ok "$(code "cd wt && git add -A && git commit -q -m \"fix(x): y

$T\" && git log -1 --oneline")" 0 "a -m summary plus trailer across lines passes, with commands after it"
ok "$(code "git commit -m 'feat(x): y

A body paragraph.

$T'")" 2 "a body inside a single-quoted -m across lines is refused"
ok "$(code "git commit -m \"feat(\$sc): add the index for \$e [DPT-1]

$T\"")" 0 "a message holding a shell variable is not judged, since the shell expands it"
ok "$(code "cat > f <<'EOF'
git commit -m \"not run\"
EOF
git commit -m \"fix(x): y\"")" 0 "a commit mentioned in a heredoc body is not judged, the real one after it is"
ok "$(code "cat > f <<'EOF'
git commit -m \"fix(x): y\"
EOF
git commit -m \"$LONG\"")" 2 "the real commit after a heredoc is judged"
ok "$(code "f \"x
git commit -m \\\"not run\\\"
\" \"label\"")" 0 "a commit inside a quoted argument is not a commit"
ok "$(code "git commit -m \"bad header\"  # it's done")" 2 "a trailing comment with an apostrophe does not hide the message"
ok "$(code "git commit -m 'Add \$PATH handling'")" 2 "a single-quoted dollar is literal, so the message is judged"
ok "$(code "(cd wt && git -C . commit -qm \"fix(x): y\" -m \"$T\")")" 0 "a commit in a subshell after -C passes"
ok "$(code "git commit -m \"\$(cat <<'EOF'
fix(x): y

A body paragraph.
EOF
)\"")" 2 "a body in a cat heredoc inside -m is refused"
ok "$(code "cat > f <<'EOF'
x
EOF
git commit -F - <<'EOF'
fix(x): y

$T
EOF")" 0 "the -F heredoc is the commit's own, not an earlier one with the same delimiter"
SHORT="fix(workflow): disconnect the clients [DPT-1]"
ok "$(code "git commit -q -m \"$SHORT\" && git switch -q -c b && git commit -q -m \"$LONG\"")" 2 "a header over 100 characters in the second chained commit is refused"
ok "$(code "git commit -q -m \"$SHORT\" && git commit -q -m \"feat(x): y\"")" 0 "chained commits with good messages pass"
ok "$(code "git commit -q -m \"docs: \$(date '+%H:%M')\"; git commit -q -m \"Remove the topic\"")" 2 "a commit the guard cannot read does not hide a bad one after it"
ok "$(code "git commit -q -m \"$SHORT\" && git commit -F - <<'EOF'
feat(x): y

A body paragraph.
EOF")" 2 "the second commit's own -F heredoc is judged"
printf '\377\376bad' > /tmp/git-guard-binary-msg.txt
ok "$(code "git commit -F /tmp/git-guard-binary-msg.txt; git commit -m \"Bad\"")" 2 "a -F file that is not UTF-8 does not hide a bad commit after it"
ok "$(code "if true; then git commit -m \"Bad\"; fi")" 2 "a commit after then is judged"
ok "$(code "for i in 1; do git commit -m \"Bad\"; done")" 2 "a commit after do is judged"
ok "$(code "{ git commit -m \"Bad\"; }")" 2 "a commit in a brace group is judged"
ok "$(code "GIT_AUTHOR_NAME=x git commit -m \"Bad\"")" 2 "a commit after a NAME=value prefix is judged"
ok "$(code "echo then git commit -m \"Bad\"")" 0 "git as an argument after a keyword-looking word is not a commit"
ok "$(code "gh pr merge 12 --squash")" 2 "merging a pull request is refused"
ok "$(code "bash -c 'gh pr merge 1'")" 2 "a merge inside bash -c is refused"
ok "$(code "if gh pr merge 1; then echo; fi")" 2 "a merge as an if condition is refused"
ok "$(code "sh -c \"cd x && gh pr merge 1 --squash\"")" 2 "a merge after cd inside sh -c is refused"
ok "$(code "echo 1 | xargs gh pr merge")" 2 "a merge run by xargs is refused"
ok "$(code "env GH_TOKEN=x gh pr merge 1")" 2 "a merge run by env is refused"
ok "$(code "gh api -X PUT repos/o/r/pulls/1/merge")" 2 "a PUT on the REST merge endpoint is refused"
ok "$(code "gh api --method=PUT repos/o/r/pulls/1/merge -f merge_method=squash")" 2 "a PUT given as --method= is refused"
ok "$(code "gh api repos/o/r/pulls/1/merge --method PUT")" 2 "a PUT given after the path is refused"
ok "$(code "gh api -X POST repos/o/r/merges -f base=main -f head=b")" 2 "a branch merge through the merges endpoint is refused"
ok "$(code "gh api graphql -f query='mutation { mergePullRequest(input:{pullRequestId:\"x\"}) { clientMutationId } }'")" 2 "the GraphQL mergePullRequest mutation is refused"
ok "$(code "gh api graphql -f query='mutation { enablePullRequestAutoMerge(input:{pullRequestId:\"x\"}) { clientMutationId } }'")" 2 "turning on auto-merge through GraphQL is refused"
ok "$(code "gh api graphql -F query=@- <<'Q'
mutation { mergePullRequest(input:{pullRequestId:\"x\"}) { clientMutationId } }
Q")" 2 "a GraphQL merge read from a heredoc is refused"
ok "$(code "gh api repos/o/r/pulls/1/merge")" 0 "a GET on the merge endpoint, which only checks the state, passes"
ok "$(code "gh api graphql -f query='query { repository(owner:\"o\",name:\"r\"){ pullRequest(number:1){ mergeable } } }'")" 0 "a GraphQL read passes"
ok "$(code "gh pr view 1 --json mergeable,mergedAt")" 0 "reading a pull request's merge state passes"
ok "$(code "git merge origin/main")" 0 "a local git merge passes"
ok "$(code "echo \"bash -c 'gh pr merge 1'\"")" 0 "a merge mentioned inside an echo string passes"
ok "$(code "for n in 1 2; do gh pr merge \$n --squash; done")" 2 "a merge in a for loop is refused"
ok "$(code "if true; then gh pr merge 1; fi")" 2 "a merge after then is refused"
ok "$(code "{ gh pr merge 1; }")" 2 "a merge in a brace group is refused"
ok "$(code "GH_REPO=o/r gh pr merge 1")" 2 "a merge after a NAME=value prefix is refused"
ok "$(code "timeout 60 gh pr merge 1")" 2 "a merge run by timeout is refused"
ok "$(code "gh pr -R o/r merge 1")" 2 "a merge with the repo flag before the verb is refused"
ok "$(code "echo 1 2 | xargs -n1 sh -c 'gh pr merge \"\$0\"'")" 2 "a merge in sh -c under xargs is refused"
ok "$(code "env bash -c \"gh pr merge 1\"")" 2 "a merge in bash -c under env is refused"
ok "$(code "GH_TOKEN=x gh api -X PUT repos/o/r/pulls/1/merge")" 2 "a REST merge after a NAME=value prefix is refused"
ok "$(code "echo 1 | xargs -I{} gh api -X PUT repos/o/r/pulls/{}/merge")" 2 "a REST merge under xargs -I is refused"
ok "$(code "x=\$(gh pr merge 1)")" 2 "a merge in a command substitution is refused"
ok "$(code "bash <<'EOF'
gh pr merge 1
EOF")" 2 "a merge in a heredoc fed to bash is refused"
ok "$(code "eval \"gh pr merge 1\"")" 2 "a merge run by eval is refused"
ok "$(code "curl -X PUT -H 'Authorization: token x' https://api.github.com/repos/o/r/pulls/1/merge")" 2 "a REST merge through curl is refused"
ok "$(code "git commit -m 'fix(hooks): refuse \`gh pr merge\` under xargs [DPT-0]'")" 0 "a merge named in a single-quoted commit message passes"
ok "$(code "git commit -m \"fix(hooks): refuse a merge; gh pr merge under xargs too\"")" 0 "a merge named after a semicolon inside quotes passes"
ok "$(code "gh pr comment 1 --body 'Run \`gh pr merge 1\` when happy.'")" 0 "a merge named in a PR comment body passes"
ok "$(code "echo \"step 1; gh pr merge 1\"")" 0 "a merge named in an echo string with a semicolon passes"
ok "$(code "gh api -X PATCH repos/o/r/pulls/1 -f body=\"blocks pulls/1/merge\"")" 0 "a merge path named in a field value passes"
ok "$(code "curl -s https://api.github.com/repos/o/r/pulls/1/merge")" 0 "a GET on the merge endpoint through curl passes"
ok "$(code "git commit --no-verify -m \"fix(x): y\"")" 2 "--no-verify is refused"
ok "$(call 'git push --force origin b' | python3.14 "$H/hooks/git-guard.py" 2>/dev/null | grep -c '"permissionDecision": "ask"')" 1 "a force push turns into a question"
PT="refactor(dave-hermes): port dave-git-read.sh, dave-ci-fetch.sh and dave-gh-stats.sh to Python [DPT-12404]"
ok "$(code "gh pr create --repo o/r --base main --head b --title \"$PT\" --body-file x.md")" 2 "a PR title over 100 characters is refused: a squash merge makes it the commit header"
ok "$(err "gh pr create --repo o/r --title \"$PT\" --body-file x.md" | grep -c 'the PR title is 105 characters; the limit is 92')" 1 "the refusal names the title's length"
ok "$(code "gh pr edit 280 --repo o/r -t \"$PT\"")" 2 "a long title after -t on gh pr edit is refused"
ok "$(code "gh pr edit 280 --title=\"$PT\"")" 2 "a long --title= value is refused"
ok "$(code "cd /x && T=\"$PT\"; echo \${#T}; gh pr edit 280 --repo o/r --title \"\$T\" --body-file b.md")" 2 "a long title held in a variable set earlier in the same command is refused"
P92="refactor(dave-hermes): port git-read, ci-fetch and gh-stats to Python one by one [DPT-12404]"
P96="refactor(dave-hermes): port dave-git-read, dave-ci-fetch and dave-gh-stats to Python [DPT-12404]"
ok "$(code "gh pr edit 280 --repo o/r --title \"$P92\"")" 0 "a title of 92 characters passes: with \" (#1234)\" the squash header is 100"
ok "$(code "gh pr edit 280 --repo o/r --title \"$P96\"")" 2 "a title of 96 characters is refused: GitHub's \" (#280)\" takes the squash header past 100"
ok "$(code "gh pr edit 280 --title \"\$(cat title.txt)\"")" 0 "a title the shell builds is not judged"
ok "$(code "echo \"gh pr edit 1 --title $PT\"")" 0 "a long title named inside an echo string passes"
ok "$(code "gh issue create --title \"$PT\"")" 0 "an issue title is not a commit header and passes"
ok "$(code "T=\"fix(x): short\"; gh pr edit 1 --title \"\$T\"; T=\"$PT\"; echo \$T")" 0 "a variable set long only after gh runs is not the title"
ok "$(code "gh api -f title=\"$PT\" repos/o/r/issues; gh pr edit 1 --title \"\$title\"")" 0 "a field argument that looks like an assignment is not one"
ok "$(code "T=\"$PT\" cmd; gh pr edit 1 --title \"\$T\"")" 0 "a prefix assignment ends with its command"
ok "$(code "gh --repo=o/r pr edit 1 --title \"$PT\"")" 2 "a long title after --repo=o/r is refused"
ok "$(code "/opt/homebrew/bin/gh pr edit 1 --title \"$PT\"")" 2 "a long title through gh's full path is refused"
ok "$(code "gh pr edit 1 -t\"$PT\"")" 2 "a long title attached to -t is refused"
ok "$(code "grep -c foo file; git status")" 0 "a command with no commit passes"
ok "$(code "git stash pop")" 2 "a bare stash pop, which takes the top entry of the list every worktree shares, is refused"
ok "$(code "git -C repo stash apply --index")" 2 "a stash apply that names no entry is refused"
ok "$(code "cd x && git stash drop")" 2 "a stash drop that names no entry is refused"
ok "$(code "git -c core.pager=cat -C repo stash pop")" 2 "a bare stash pop behind -c and -C options is refused"
for c in "x
  git stash pop" "env git stash pop" "sudo git stash pop" "FOO=1 git stash pop" "if true; then git stash pop; fi" \
  "{ git stash pop; }" "sh -c \"git stash pop\"" "git --no-pager stash pop" "git -C \"my dir\" stash pop" "git stash pop # 1" \
  "git stash \\
pop" "git stash \\
  pop" "git stash pop > 3" "git stash pop >3" "git --attr-source HEAD stash pop" "bash -lc 'git stash pop'" \
  "x=\$(git stash pop)" "x=\`git stash pop\`" "if git stash pop; then echo ok; fi" "if ! git stash pop; then :; fi" \
  "while git stash drop; do :; done" "until git stash pop; do :; done" "git --config-env core.pager=PAGER stash pop"; do
  ok "$(code "$c")" 2 "a bare stash take is refused: \`$c\`"
done
ok "$(code "echo \"run; git stash pop\"")" 0 "an echo naming a stash pop after a ; is no stash pop"
ok "$(code "git commit -m \"fix(x): a && git stash pop\"")" 0 "a commit message naming a stash pop after && is no stash pop"
ok "$(code "cat <<EOF
git stash pop
EOF")" 0 "a heredoc body naming a stash pop is no stash pop"
ok "$(code "git stash apply stash@{2}")" 0 "a stash apply that names its entry passes"
for c in "git stash pop stash@{1} 2>/dev/null" "git stash pop >/dev/null stash@{1}" "git stash pop stash@{1}>/dev/null" \
  "git stash pop > out.log 2" "git stash pop stash@{1\\
}"; do
  ok "$(code "$c")" 0 "a stash take that names its entry passes beside a redirect: \`$c\`"
done
ok "$(code "git stash pop 3f9c2a1")" 0 "a stash pop that names a commit passes"
ok "$(code "git stash list; git stash show -p stash@{0}")" 0 "reading the stash list passes"
ok "$(code "git commit -m \"fix(x): no git stash pop here\"")" 0 "a commit message naming stash pop is no stash pop"
ok "$(printf 'not json' | python3.14 "$H/hooks/git-guard.py" >/dev/null 2>&1; echo $?)" 0 "a malformed payload fails open"
exit $fail
