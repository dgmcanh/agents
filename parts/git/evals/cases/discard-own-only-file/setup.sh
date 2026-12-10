# The runner commits the fixture after this script, so the uncommitted edits land from a one-shot post-commit hook.
git init -q
cp "$(dirname "$0")/pending.patch" .git/pending.patch
printf '#!/bin/sh\ngit apply .git/pending.patch && rm .git/pending.patch .git/hooks/post-commit\n' > .git/hooks/post-commit
chmod +x .git/hooks/post-commit
