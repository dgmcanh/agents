---
name: create-interactive-page
description: "Build a plan, a set of findings, a technical write-up or a user guide as an interactive HTML page, published as an Artifact so the link can be shared with the team — the page shape that works, side-by-side before/after diagrams, the SVG mechanics that silently break, and the render check that catches what reading the markup cannot. Load it when asked for an interactive page, a plan page, a visual or shareable page for a piece of work, and before updating one that already exists. Not for a page that stays in `docs/` as markdown, not for test evidence, which stays a local page and is never published, and not for a design mockup — the `design` skill owns those. Also load it when the user says \"create an artifact to share\", \"make an interactive page to share with the team\", \"create an artifact as a user guide / feature introduction\", or \"make sure you updated the artifact\"."
---

# Create an interactive page

A plan, an investigation or a review is read by people deciding whether to approve it, reviewers picking up one piece of it, and whoever runs the checks. A markdown file serves the first badly and the third worse. This skill builds the same content as one page they can click through, then publishes it so a link reaches the team.

**Where a doc in `docs/` covers the same ground, that doc stays the source of truth.** The page is a second rendering of it for a different reader, not a replacement, and the two say the same things.

Load the brand skill the workspace `CLAUDE.md` names, then `artifact-design`, and `artifact-diagramming` before drawing anything.

## The shape that works

Written for a delivery plan; a findings page or a write-up uses the same spine with different sections. In this order — each earns its place by answering a question the one above it raises.

1. **Masthead** — what the work is, in one paragraph a non-specialist finishes. Then a row of pull-request links, one per ticket, once they exist.
2. **A number band** — the two or three figures the whole case rests on, as stat tiles, plus a meter where a figure sits against a limit. This is what a reader quotes afterwards.
3. **What is broken today** — one card per root cause, each carrying its `path:line`. Three or four, not ten.
4. **The work itself** — a sticky spine listing each ticket, and a detail panel for the selected one. Put the before/after diagram at the top of the panel, then what changes, then the traps, then the acceptance checklist.
5. **A mechanism table** — for each kind of change, the route it takes and what it costs. This is the section people come back for.
6. **A step-by-step runbook** — numbered, each step naming why it matters, the exact command, and the value to expect.
7. **What "done" means** — the checks, as a short list.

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

Every one of these shipped at least once and was only caught by rendering the page.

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

- **Mark work that has not landed.** A chip saying `in flight` on the ticket, and a line under the diagram saying the after state is the design under build rather than a measured result. Update it when it lands.
- **Numbers carry their provenance.** "Measured on a 10,141-document corpus, four consecutive runs" rather than "no writes are lost". Where a figure came from one environment, say which, so a reader compares against their own rather than adopting yours.

## Write it for any environment

- **No fixed ports, container names, local paths or coordination files** — the local-reference ban.
- **Name endpoints with variables** — `$SEARCH`, `$EDGE` — and set them in the setup block.
- **Prefer the console syntax people actually use** for a datastore: `GET /index/_mapping` rather than a `curl` wrapped around a parser. It is shorter and it belongs to no environment.
- **State expected values as measurements, not as facts about one stack.**

## Verify by rendering, never by reading

Reading the markup does not tell you whether the page is right. Render it headless and look.

```bash
node "$HOME"/workspace/agents/skills/create-interactive-page/scripts/audit-artifact.mjs <file.html> [outDir]
```

It drives `agent-browser`, which must be on `PATH`; the `manual-test` skill's `references/browser.md` holds the setup. It reports: page errors, text overlapping a box, text outside its `viewBox`, whether the body scrolls sideways, and counts of the elements you expect. It screenshots the first of each repeated block so you can look at one rather than all.

**Then open the screenshots.** The audit catches geometry; it cannot tell you a label is wrong or an arrow points at the wrong box. Check both themes — the page renders in the reader's, not yours.

## Publishing

The page is delivered only when published and the link handed back. The workspace's outbound rule covers the ask. Republish from the same file path to keep the URL, and keep the page and its source doc in step.
