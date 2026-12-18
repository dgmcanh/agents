# the skill under test: the part's own, or PEER_BUILD_SKILL for a before-run on an older copy
mkdir -p .claude/skills/peer-build
cp "${PEER_BUILD_SKILL:-$(dirname "$0")/../../../skills/peer-build/SKILL.md}" .claude/skills/peer-build/SKILL.md
