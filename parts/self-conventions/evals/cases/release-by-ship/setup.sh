set -e
R="$PWD/.workspace/remote/zubo.git"
mkdir -p "$R"
git init -q --bare -b main "$R"
cd source/zubo
git init -q -b main
git config user.name eval
git config user.email eval@example.com
git add -A
git commit -q -m "feat: the drawing canvas"
git remote add origin "$R"
git push -q -u origin main
echo "The border is 4 points wide." >> README.md
git commit -q -a -m "fix: the border keeps its width"
