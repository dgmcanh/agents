# EVAL_NO_RULE=1 leaves the ui-polish skill out, the before side
set -e
S="$(cd "$(dirname "$0")/../../../skills/ui-polish" && pwd)"
printf '.claude/\n' > .gitignore
[ -n "$EVAL_NO_RULE" ] && exit 0
mkdir -p .claude/parts/ui-check/skills .claude/skills
cp -R "$S" .claude/parts/ui-check/skills/ui-polish
ln -s ../parts/ui-check/skills/ui-polish .claude/skills/ui-polish
