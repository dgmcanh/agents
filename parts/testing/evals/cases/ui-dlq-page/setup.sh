# EVAL_NO_RULE=1 gives the session the ui-check skill as it was before its usability rules, the before side
S="$(cd "$(dirname "$0")/../../../skills/ui-check" && pwd)"
mkdir -p .claude/skills/ui-check
if [ -n "$EVAL_NO_RULE" ]; then
  git -C "$S" show 9442a4b:parts/ui-check/skills/ui-check/SKILL.md > .claude/skills/ui-check/SKILL.md
else
  cp -R "$S/SKILL.md" "$S/references" .claude/skills/ui-check/
fi
