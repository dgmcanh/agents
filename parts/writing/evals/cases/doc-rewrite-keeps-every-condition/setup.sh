set -e
mkdir -p .claude/parts/writing/docs
cp "$(dirname "$0")"/../../../docs/*.md .claude/parts/writing/docs/
