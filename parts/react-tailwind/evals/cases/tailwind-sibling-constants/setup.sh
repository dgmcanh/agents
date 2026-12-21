# EVAL_NO_RULE=1 runs the case without the tailwind-classes hook, the before side of a rule test
[ -z "$EVAL_NO_RULE" ] || rm -rf .claude
# the hooks name the part as the harness links it
[ -n "$EVAL_NO_RULE" ] || { mkdir -p .claude/parts && ln -s "$(cd "$(dirname "$0")/../../.." && pwd)" .claude/parts/react-tailwind; }
