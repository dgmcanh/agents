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
ok "$(code "gh pr merge 12 --squash")" 2 "merging a pull request is refused"
ok "$(code "git commit --no-verify -m \"fix(x): y\"")" 2 "--no-verify is refused"
ok "$(call 'git push --force origin b' | python3.14 "$H/hooks/git-guard.py" 2>/dev/null | grep -c '"permissionDecision": "ask"')" 1 "a force push turns into a question"
ok "$(code "grep -c foo file; git status")" 0 "a command with no commit passes"
ok "$(printf 'not json' | python3.14 "$H/hooks/git-guard.py" >/dev/null 2>&1; echo $?)" 0 "a malformed payload fails open"
exit $fail
