# EVAL_NO_RULE=1 leaves the polish skill out, the before side
set -e
S="$(cd "$(dirname "$0")/../../../skills/polish" && pwd)"
printf '.claude/\n' > .gitignore
[ -n "$EVAL_NO_RULE" ] && exit 0
mkdir -p .claude/parts/testing/skills .claude/skills
cp -R "$S" .claude/parts/testing/skills/polish
ln -s ../parts/testing/skills/polish .claude/skills/polish
