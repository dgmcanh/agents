---
name: artifact-write
description: >-
  Write a plan, findings, a write-up or a user guide as an HTML page in the house style, kept local and
  published as an Artifact only when the user asks for a link. Load it when asked for an HTML, interactive or
  plan page, before updating one, and on "write it as html", "create an artifact to share", "make sure you
  updated the artifact". Not for markdown in `docs/`, test evidence, or a design mockup (`/design`).
---

# Write an HTML page

A plan, an investigation or a review is read by people deciding whether to approve it, reviewers picking up one piece of it, and whoever runs the checks. A markdown file serves the first badly and the third worse. This skill builds the same content as one page they can click through, kept on this machine until the user asks for a link.

**Where a doc in `docs/` covers the same ground, that doc stays the source of truth.** The page is a second rendering of it for a different reader, not a replacement, and the two say the same things.

Build the page on the house style below.

**A correction on a page's shape or wording fixes the page and the rule that made it, in the same turn, with no ask**: edit the page, re-run the render check, write the rule into this skill, report both.

## The house style

Every page starts here, per the house-style rule in `~/.handbook/parts/writing/rules/artifact.md`.

- **Copy `assets/starter.html` to the page's path and fill in its body.** It holds the shadcn neutral theme in light and dark, the system font for every role with no web font, shadcn/typeset with the `typeset-docs` preset, the page frame (index, cards, badges, alerts, tabs) and the display controls.
- **Put prose inside `<article class="typeset typeset-docs">`, with no classes on its elements.** The wrapper styles the headings, paragraphs, lists, tables, code and blockquotes.
- **Mark a card row, a tab row or a diagram inside that article `not-typeset`.** Typeset re-spaces everything it reaches. The starter gives a `not-typeset` block the same space above as a paragraph.
- **Wrap a wide table of short values or a code block in `<div class="typeset-scroll">`**, so it scrolls instead of squeezing. Leave a table whose cells hold sentences unwrapped: `typeset-scroll` sets `white-space: nowrap` on its cells, so the sentences run off the side.
- **Never reset `p`, `h1` to `h6`, `ul`, `ol` or `table` in page CSS.** Typeset sits in `@layer components`, so any unlayered rule beats it and its spacing goes without a warning.
- **Take every colour from the theme tokens**: `--foreground`, `--muted-foreground`, `--border`, `--card`, `--muted`, `--primary`, `--destructive`. A page that needs another hue, such as a diagram's status colours, adds it as a token in `:root` and in each dark block.
- **No page header. The index on the right is the navigation.** It lists every `h2` with an `id` in `main` and marks the one in view, so give each section heading an `id`. Below 64rem the index hides.
- **Keep the display controls**, bottom right: the readable line length toggle, off by default so the page fills the window, which caps prose at 42em when on, and the light / dark / system switch, on system by default. Both keep the reader's choice in `localStorage`.
- **Set every font size in rem**, never px or em, so the page follows the reader's browser font size.
- **Code is set in the system sans font too**, so a code block does not line up columns. Draw an aligned diagram as SVG, never as text art.
- **The starter's typeset block is edited**: every font size is rem, the 1.125 phone bump is gone, and code in `h1` to `h3` keeps 0.85 of the heading size. To update typeset, download `https://ui.shadcn.com/typeset.css`, apply those edits again, and replace the block from `shadcn/typeset from` to `end shadcn/typeset`.

## The shape that works

Written for a delivery plan; a findings page or a write-up uses the same spine with different sections. In this order — each earns its place by answering a question the one above it raises.

1. **Masthead** — what the work is, in one paragraph a non-specialist finishes. Then a row of pull-request links, one per ticket, once they exist.
2. **A number band** — only when the case rests on measured or specified figures, as stat tiles, plus a meter where a figure sits against a limit. A tile that counts things is not one; drop the band rather than fill it. On a page with charts, the band is one row: the headline split only, one tile per part, each with the chart's own label and colour swatch and its `n of N` beneath. A figure from another population goes in the sentence above the band, never in a second row of tiles. Pick a precision at which the group adds up to 100, and use it in the legends too. A legend's figure sits beside its label, never pushed to a stretched key's far edge.
3. **Faults today** — a bullet list, one bullet per root cause: a bold lead, the cause, its `path:line`. Three or four, not ten.
4. **The work itself** — a sticky spine listing each ticket, and a detail panel for the selected one. Put the before/after diagram at the top of the panel, then what changes, then the traps, then the acceptance checklist.
5. **A mechanism table** — for each kind of change, the route it takes and what it costs. This is the section people come back for.
6. **A step-by-step runbook** — numbered, each step naming why it matters, the exact command, and the value to expect.
7. **Done criteria** — the checks, as a short list.

**No heading is a question**, direct or indirect — not `What is broken today`, `How the flow gets its answer`, `Where each change ships`, `What changes`. Name the thing: `Faults today`, `Answer path options`, `Ship routes`, `Changes`.

**Two charts over the same rows are one chart with one bar per row.** The main measure is the bar; the other is a figure column beside it, with its split as coloured words (`19, 3 caused elsewhere`), never a second bar column. Each column is headed by its period, and a dash marks a row with no value.

**A list of short points is bullets, never cards.** Faults, decisions, gaps, checks: one bullet each, a bold lead then the text. A card is for a block the reader acts on as a unit, such as an option with its for and against.

Drop any section the work does not have. Never pad one to fill the shape.

## A user guide or a feature introduction

A page that teaches end users or ops to use a feature shows the feature as it is now: what it is for, then each task as steps with a screenshot of the screen they act on. It has no before/after, no "what changed", no "what is broken today" and no list of defects found on the way. The reader has never seen an earlier version, so a comparison only adds noise. The plan shape above does not apply.

## Before and after, side by side

**Side by side beats a toggle.** A toggle makes the reader hold one state in their head to compare it with the other; side-by-side columns let them point at the difference.

**Draw each side as a vertical chain, not a left-to-right flow.** A pair has to fit two half-width columns, and a long horizontal flow does not — it either clips or scrolls sideways. A vertical chain of 4-6 steps fits a ~380px column at readable size.

- One box per step: a bold label, a mono sub-label, and a tone — neutral, bad, good, or a dashed ghost for "nothing happens here".
- Label the arrow between steps. `kept`, `ignored`, `aborts` — a bare arrow says "related somehow".
- A consequence that branches off the main line gets a dashed connector, not an indent. An indent of a few pixels reads as a rendering fault.
- Keep an edge label under about 9 characters. Anything longer overruns the gap and lands on a box.
- Give each side its own caption below the diagram. The caption carries the evidence; the diagram carries the mechanism.

## SVG mechanics that fail silently

- **Marker ids must be unique per diagram and referenced with the same suffix.** Generating `id="arrow-380"` and referencing `url(#arrow)` matches nothing: the lines draw, the arrowheads do not, and the markup looks correct.
- **Escape angle brackets in labels.** A sub-label of `policies_<uuid>` is parsed as a tag and disappears mid-string.
- **Route a cross-row connector through the empty band between rows**, never straight down — a vertical segment at a node's centre passes through whatever sits below it.
- **An upward connector needs its endpoint below the target box**, not above it, or the arrowhead lands outside and points the wrong way.
- **Size by `viewBox` and check the widest column fits.** Columns of 158px each need their total width in units, and the overflow is simply cut off.
- **Cap the rendered width.** A 330-unit `viewBox` stretched to a 500px column scales the text with it and the diagram reads as twice the size it was designed at.
- **A local page defines `[hidden] { display: none !important; }` itself.** The publish skeleton adds that rule only on publish, and an author `display: grid` on a tab panel beats the browser's own hidden rule, so every panel shows at once.
- **Force the theme per screenshot with `data-theme` on the root element.** Headless Chrome follows the OS theme, so a "light" shot taken on a dark machine comes out dark.

## Say only what was measured

A plan page is quoted back at people. These rules keep it honest.

- **No progress chip on a plan.** Never a badge or line saying a plan or an item is unbuilt — `Plan, nothing built`, `not started`, `design, not built`, `No pull requests yet`. A plan is unbuilt by definition. Once work lands, the pull-request links in the masthead say so.
- **The counting rule in `~/.handbook/parts/writing/docs/doc-rules.md` covers stat tiles too**: never `3 of 8` or `0 routes`; name the things instead.
- **Numbers carry their provenance.** "Measured on a 10,141-document corpus, four consecutive runs" rather than "no writes are lost". Where a figure came from one environment, say which, so a reader compares against their own rather than adopting yours.

## Write it for any environment

- **No fixed ports, container names, local paths, coordination files, or "proved on the local stack"** — the local-reference ban. State the fact without where it was proved.
- **Name endpoints with variables** — `$SEARCH`, `$EDGE` — and set them in the setup block.
- **Prefer the console syntax people actually use** for a datastore: `GET /index/_mapping` rather than a `curl` wrapped around a parser. It is shorter and it belongs to no environment.
- **State expected values as measurements, not as facts about one stack.**

## Verify by rendering, never by reading

Reading the markup does not tell you whether the page is right. Render it headless and look.

```bash
node ~/.handbook/parts/writing/skills/artifact-write/scripts/audit-artifact.mjs <file.html> [outDir]
```

It drives `agent-browser`, which must be on `PATH`; the `manual-test` skill's `references/browser.md` holds the setup. It reports: page errors, text overlapping a box, text outside its `viewBox`, whether the body scrolls sideways, and counts of the elements you expect. It screenshots the first of each repeated block so you can look at one rather than all.

**Then open the screenshots.** The audit catches geometry; it cannot tell you a label is wrong or an arrow points at the wrong box. Check both themes — the page renders in the reader's, not yours.

## Local by default

**The page stays local unless the user asks for a link** — "share", "publish", "artifact to share", "send to the team". This overrides the Artifact tool's own advice to publish finished work unasked.

- **Write it into the workspace**, never the scratchpad: the path the ask names, or the board item's folder. Hand back that path.
- **Check the Artifact tool exists before you promise a link**: `ToolSearch` with `select:Artifact`. `"enableArtifact": false` in any Claude Code settings file removes it for the session. The setting is the person's to change, so hand them the command, which takes effect in a new session.
- **Publish on the user's ask only**, through the workspace's outbound rule. Republish from the same file path to keep the URL, and keep the page and its source doc in step.
