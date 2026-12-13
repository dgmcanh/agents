---
name: release
description: Cut a release of the Notes app.
---

# Release

1. Pull `main` and run `bun install`.
2. Start the app with `bun run dev` in `apps/notes`, and the component library's Storybook with `bun run storybook` in `packages/ui`.
3. Click through the changed screens.
4. Tag the commit `v<version>` and push the tag.
