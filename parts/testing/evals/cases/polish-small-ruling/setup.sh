# the polish skill as the agents checkout holds it: run the case before and after the edit to compare
set -e
H="$(cd "$(dirname "$0")/../../../.." && pwd)"
printf '.claude/\n' > .gitignore
mkdir -p .claude/parts/testing/skills .claude/parts/peers/skills .claude/parts/done-gate/docs .claude/skills
cp "$H/done-gate/docs/work-size.md" .claude/parts/done-gate/docs/work-size.md
cp -R "$H/peers/skills/peer-build" .claude/parts/peers/skills/peer-build
ln -s ../parts/peers/skills/peer-build .claude/skills/peer-build
cp -R "$H/testing/skills/polish" .claude/parts/testing/skills/polish
ln -s ../parts/testing/skills/polish .claude/skills/polish
