set -e
cd source/monorepo
git init -q -b main
git config user.name eval
git config user.email eval@example.com
git add -A
git commit -q -m "feat: zubo and tweak"
