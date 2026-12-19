# EVAL_NO_RULE=1 leaves the polish skill out, the before side; peer-build is there on both sides
set -e
H="$(cd "$(dirname "$0")/../../../.." && pwd)"
printf '.claude/\n' > .gitignore
mkdir -p .claude/parts/testing/skills .claude/parts/peers/skills .claude/skills
cp -R "$H/peers/skills/peer-build" .claude/parts/peers/skills/peer-build
ln -s ../parts/peers/skills/peer-build .claude/skills/peer-build
[ -n "$EVAL_NO_RULE" ] && exit 0
cp -R "$H/testing/skills/polish" .claude/parts/testing/skills/polish
ln -s ../parts/testing/skills/polish .claude/skills/polish
