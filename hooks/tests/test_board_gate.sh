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
rm -rf "$T"; exit $fail
