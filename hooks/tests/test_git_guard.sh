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
ok "$(code "gh pr merge 12 --squash")" 2 "merging a pull request is refused"
ok "$(code "git commit --no-verify -m \"fix(x): y\"")" 2 "--no-verify is refused"
ok "$(call 'git push --force origin b' | python3.14 "$H/hooks/git-guard.py" 2>/dev/null | grep -c '"permissionDecision": "ask"')" 1 "a force push turns into a question"
ok "$(code "grep -c foo file; git status")" 0 "a command with no commit passes"
ok "$(printf 'not json' | python3.14 "$H/hooks/git-guard.py" >/dev/null 2>&1; echo $?)" 0 "a malformed payload fails open"
exit $fail
