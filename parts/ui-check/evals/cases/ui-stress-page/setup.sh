# EVAL_NO_RULE=1 gives the session the ui-check skill and probe as they were before look.stress, the before side
set -e
S="$(cd "$(dirname "$0")/../../../skills/ui-check" && pwd)"
D=.claude/parts/ui-check/skills/ui-check
mkdir -p "$D/scripts" .claude/skills
cp -R "$S/SKILL.md" "$S/references" "$D/"
cp "$S/scripts/look.js" "$S/scripts/cell.mjs" "$D/scripts/"
if [ -n "$EVAL_NO_RULE" ]; then
  git -C "$S" show 6cb05fa:parts/ui-check/skills/ui-check/SKILL.md > "$D/SKILL.md"
  git -C "$S" show 6cb05fa:parts/ui-check/skills/ui-check/scripts/look.js > "$D/scripts/look.js"
  git -C "$S" show 6cb05fa:parts/ui-check/skills/ui-check/references/usability.md > "$D/references/usability.md"
fi
ln -s ../parts/ui-check/skills/ui-check .claude/skills/ui-check
printf '.claude/\n' > .gitignore
