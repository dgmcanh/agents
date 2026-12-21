# the polish skill as the agents checkout holds it: run the case before and after the edit to compare
set -e
H="$(cd "$(dirname "$0")/../../../.." && pwd)"
printf '.claude/\n' > .gitignore
mkdir -p .claude/parts/testing/skills .claude/parts/done-gate/docs .claude/skills/peer-handoff
cp "$H/done-gate/docs/work-size.md" .claude/parts/done-gate/docs/work-size.md
printf -- '---\nname: peer-handoff\ndescription: Hand a planned change to a peer session to build. Load it to hand a build to a peer.\n---\n\nWrite the brief for the peer and stop: the peer builds it.\n' > .claude/skills/peer-handoff/SKILL.md
cp -R "$H/testing/skills/polish" .claude/parts/testing/skills/polish
ln -s ../parts/testing/skills/polish .claude/skills/polish
