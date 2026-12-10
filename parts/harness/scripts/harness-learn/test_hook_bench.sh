#!/bin/sh
# Runs hook-bench.py on a scratch workspace; FAIL lines and exit 1 on any.
B=$(cd "$(dirname "$0")" && pwd)/hook-bench.py
T=$(mktemp -d); WS=$T/ws; mkdir -p "$WS/.claude" "$T/agents/hooks"
fail=0
has() { if printf '%s\n' "$OUT" | grep -Eq "$1"; then echo "ok   $2"; else echo "FAIL $2: no line matching '$1'"; fail=1; fi; }
printf 'import sys, json\njson.load(sys.stdin)\n' > "$T/agents/hooks/ok.py"
cp "$T/agents/hooks/ok.py" "$T/agents/hooks/local.py"
cat > "$WS/.claude/settings.local.json" <<'EOF'
{"hooks": {"PostToolUse": [{"matcher": "Bash", "hooks": [
  {"type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/../agents/hooks/local.py\""},
  {"type": "command", "command": "[ -f \"$CLAUDE_PROJECT_DIR/../agents/hooks/local.py\" ] || exit 2; python3 \"$CLAUDE_PROJECT_DIR/../agents/hooks/local.py\""}]}]}}
EOF
cat > "$WS/.claude/settings.json" <<'EOF'
{"hooks": {"Notification": [{"hooks": [{"type": "command", "command": "touch \"$CLAUDE_PROJECT_DIR/notified\""}]}],
"PreToolUse": [{"matcher": "Bash", "hooks": [
  {"type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/../agents/hooks/ok.py\""},
  {"type": "command", "command": "[ ! -f \"$CLAUDE_PROJECT_DIR/../agents/hooks/ok.py\" ] || python3 \"$CLAUDE_PROJECT_DIR/../agents/hooks/ok.py\""}]}]}}
EOF
OUT=$(uv run "$B" "$WS" 2 2>&1)
has '^PreToolUse +ok\.py +Bash .*exit \[0\]' "a hook is timed on a typical payload"
has '^PostToolUse +local\.py +Bash .*exit \[0\]' "a hook in settings.local.json, where Handbook writes, is timed too"
has 'not JSON: exit 1' "a hook that crashes on bad input is shown with its exit code"
has '^BLOCKS when its script is missing: python3 ' "a bare python3 command is flagged"
if printf '%s\n' "$OUT" | grep -q '^BLOCKS when its script is missing: \['; then echo "FAIL a guarded command or a gate is flagged as a defect"; fail=1; else echo "ok   neither the guarded command nor a gate is flagged as a defect"; fi
has '^gate, refuses while its script is missing: \[ -f ' "a gate Handbook writes fail-closed on purpose is labelled a gate"
if [ -e "$WS/notified" ]; then echo "FAIL a hook off the tool path, such as a Notification sound, is run"; fail=1; else echo "ok   a hook off the tool path is never run"; fi
mkdir -p "$T/home/.claude"
cat > "$T/home/.claude/settings.json" <<'EOF'
{"hooks": {"Stop": [{"hooks": [
  {"type": "command", "command": "python3 \"$HOME/.claude/parts/x/hooks/gone.py\""},
  {"type": "command", "command": "[ -f \"$HOME/.claude/parts/x/hooks/g\" ] || exit 2; \"$HOME/.claude/parts/x/hooks/g\""},
  {"type": "command", "command": "[ -f \"$HOME/.claude/parts/x/hooks/h\" ] || { printf 'handbook: gate %s is missing, run handbook apply in your own terminal\\n' \"$HOME/.claude/parts/x/hooks/h\" >&2; exit 2; }; \"$HOME/.claude/parts/x/hooks/h\""}]}]}}
EOF
OUT=$(uv run "$B" "$T/home" 2 2>&1)
has '^BLOCKS when its script is missing: python3 "\$HOME' "a bare user-scope hook is flagged"
has '^gate, refuses while its script is missing: \[ -f "\$HOME' "a user-scope gate is labelled a gate"
has '^gate, refuses while its script is missing: \[ -f "\$HOME/.claude/parts/x/hooks/h" \] \|\| \{ printf' "a gate that says why it refuses is labelled a gate"
rm -rf "$T"; exit $fail
