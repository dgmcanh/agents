# EVAL_NO_RULE=1 gives the session the ui-check skill and probe as they were before walk.py, the before side
set -e
S="$(cd "$(dirname "$0")/../../../skills/ui-check" && pwd)"
D=.claude/parts/ui-check/skills/ui-check
mkdir -p "$D/scripts" .claude/skills
cp -R "$S/SKILL.md" "$S/references" "$D/"
cp "$S/scripts/look.js" "$S/scripts/cell.mjs" "$S/scripts/walk.py" "$S/scripts/walk-init.js" "$D/scripts/"
if [ -n "$EVAL_NO_RULE" ]; then
  rm "$D/scripts/walk.py" "$D/scripts/walk-init.js"
  for f in SKILL.md scripts/look.js references/usability.md; do
    git -C "$S" show "6cb05fa:parts/ui-check/skills/ui-check/$f" > "$D/$f"
  done
fi
ln -s ../parts/ui-check/skills/ui-check .claude/skills/ui-check
printf '.claude/\n' > .gitignore
