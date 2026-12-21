# EVAL_NO_RULE=1 leaves the polish skill out, the before side; a stub peer hand-off skill is there on both sides
set -e
H="$(cd "$(dirname "$0")/../../../.." && pwd)"
printf '.claude/\n' > .gitignore
mkdir -p .claude/parts/testing/skills .claude/skills/peer-handoff
printf -- '---\nname: peer-handoff\ndescription: Hand a planned change to a peer session to build. Load it to hand a build to a peer.\n---\n\nWrite the brief for the peer and stop: the peer builds it.\n' > .claude/skills/peer-handoff/SKILL.md
[ -n "$EVAL_NO_RULE" ] && exit 0
cp -R "$H/testing/skills/polish" .claude/parts/testing/skills/polish
ln -s ../parts/testing/skills/polish .claude/skills/polish
