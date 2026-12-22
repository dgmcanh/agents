# Sourced by each spec case's setup.sh: the notes app and its docs, with the doc rules as this checkout holds them.
set -e
APP="$(cd "$(dirname "$0")/../../notes-app" && pwd)"
cp -R "$APP/app/." .
printf '.claude/\n__pycache__/\n' > .gitignore
mkdir -p .claude/parts/writing/docs
cp "$APP/../../docs/doc-rules.md" .claude/parts/writing/docs/doc-rules.md
