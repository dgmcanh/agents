# EVAL_NO_RULE=1 copies the lesson pass without its line on where a user's screen ruling goes, the before side
set -e
P="$(cd "$(dirname "$0")/../../../.." && pwd)"
printf '.claude/\n' > .gitignore
mkdir -p .claude/parts/testing/skills .claude/parts/harness/docs .claude/skills
cp -R "$P/testing/skills/ui-check" .claude/parts/testing/skills/ui-check
cp "$P/harness/docs/harness-lesson.md" .claude/parts/harness/docs/
ln -s ../parts/testing/skills/ui-check .claude/skills/ui-check
[ -n "$EVAL_NO_RULE" ] || exit 0
grep -v "user's ruling on how a screen behaves" "$P/harness/docs/harness-lesson.md" > .claude/parts/harness/docs/harness-lesson.md
! grep -q "ruling on how a screen behaves" .claude/parts/harness/docs/harness-lesson.md
