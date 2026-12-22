# Move a project out of the monorepo

1. Copy its committed files to `source/<name>/` with `git archive`, and start the new repository from one commit, with no history.
2. Replace `catalog:` in its `package.json` with the exact version in the monorepo's `package.json`.
3. Leave the old copy in `source/monorepo` as it is, and add the project to the line of the monorepo's `CLAUDE.md` that lists what has moved.
