# the skill under test: the part's own, or PARK_SKILL for a before-run on an older copy
mkdir -p .claude/skills/park
cp -R "$(dirname "$0")/../../../skills/park/assets" .claude/skills/park/
cp "${PARK_SKILL:-$(dirname "$0")/../../../skills/park/SKILL.md}" .claude/skills/park/SKILL.md
qboard init >/dev/null
qboard add greet main greet.1 --title "greet.py takes a name" >/dev/null
qboard mv greet.1 in-progress >/dev/null
