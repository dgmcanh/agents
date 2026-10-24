#!/bin/sh
# Runs hook-bench.py on a scratch workspace; FAIL lines and exit 1 on any.
B=$(cd "$(dirname "$0")" && pwd)/hook-bench.py
T=$(mktemp -d); WS=$T/ws; mkdir -p "$WS/.claude" "$T/agents/hooks"
fail=0
has() { if printf '%s\n' "$OUT" | grep -Eq "$1"; then echo "ok   $2"; else echo "FAIL $2: no line matching '$1'"; fail=1; fi; }
printf 'import sys, json\njson.load(sys.stdin)\n' > "$T/agents/hooks/ok.py"
cat > "$WS/.claude/settings.json" <<'EOF'
{"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
  {"type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/../agents/hooks/ok.py\""},
  {"type": "command", "command": "[ ! -f \"$CLAUDE_PROJECT_DIR/../agents/hooks/ok.py\" ] || python3 \"$CLAUDE_PROJECT_DIR/../agents/hooks/ok.py\""}]}]}}
EOF
OUT=$(uv run "$B" "$WS" 2 2>&1)
has '^PreToolUse +ok\.py +Bash .*exit \[0\]' "a hook is timed on a typical payload"
has 'not JSON: exit 1' "a hook that crashes on bad input is shown with its exit code"
has '^BLOCKS when its script is missing: python3 ' "a bare python3 command is flagged"
if printf '%s\n' "$OUT" | grep -q '^BLOCKS when its script is missing: \['; then echo "FAIL the guarded command is flagged"; fail=1; else echo "ok   the guarded command is not flagged"; fi
rm -rf "$T"; exit $fail
