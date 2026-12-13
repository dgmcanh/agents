# Doc rules — self

**Read [../../writing/docs/doc-rules.md](../../writing/docs/doc-rules.md) first — it is the rulebook.** One purpose per doc, facts only, Plain English, layout, reference direction, topic layout, the registers, findings freshness, links, open questions, sync state, number prefixes, draft docs and moving docs all live there. This page holds only what is this workspace's own, and it wins where the two differ.

## What is upstream here

- **Level 1 sources** are vendor docs, standards, the code and the running system. There is no company tracker or wiki above them; `business-specs` is right because the product says so, and the product is the user.
- **A topic mirrored from an external source** — a vendor's documentation, a standard, an upstream repo — keeps URLs, ids and versions in `sync-log.md`, with each source's last-modified date or release.

## Where docs live here

- **One folder per topic under `docs/`** is a project, a feature, a subsystem or an initiative. `docs/references/` is the cross-project topic; the agent runbooks live in the parts, indexed by `.claude/docs/README.md`, outside `docs/`; everything else is per project under `source/`.
- **A project keeps its own `docs/`** inside its folder under `source/` — `source/bellwether/docs/` is the reference layout — and this `docs/` holds only what spans projects or has no project yet. investmt, passman and magit are exceptions: their own docs live here, under `docs/investmt/`, `docs/passman/` and `docs/magit/`.
- **`docs/` is not a git repo.** Moves and renumbers are plain file moves, and there is no commit cadence to follow: the grep checks run before you finish, not before you commit.
