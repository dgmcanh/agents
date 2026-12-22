---
name: ui-check
description: >-
  Prove a rendered UI is usable and looks right before a person sees it: the task table and task walk, the
  composition rule, the geometry probe, the frame capture of each transition, the mode matrix and the screenshot
  read. Load it before you build or change a component, page, style or transition, when a tester takes a UI
  item, and on "make the ui perfect", "bad ux", "not usable", "check the look", "it just jumps" or "broken on
  mobile". Not for choosing a look (`frontend-design`) or the test gate (`manual-test`).
---

# UI check

A model reading a screenshot misses most UI faults, so the pass below measures first and looks second; `~/.handbook/parts/testing/docs/ui-check-reference.md` holds the sources and the figures.

## The task rule

**A screen is built from its task table and walked before it is handed back.** Before the first edit of a new screen, or of a change to a task's steps, read [references/usability.md](references/usability.md): the task table, the defaults, the feedback after an action, the actions, the structure and the dead ends. Its task walk is the last step of the pass below. A screen that meets every spec line and every look check can still fail the people who use it.

## The precedent rule

**A screen or a control starts from its precedent.** Before the first edit, trace the user's rulings on its subject in the project's decision logs and the board items' logs, then name the closest screen or control that already exists: in the same app, then in the sister apps on the same component library. Copy its component, variant, size, spacing, corners and states, and read [references/taste.md](references/taste.md). The hand-back names the precedent and each departure from it, with its reason. A screen with no precedent is a new direction, which `taste.md` covers.

## The transition rule

**A UI element that changes on a state change gets a transition on each property that changes**: size (`width`, `height`, `max-height`), place (`translate`, `inset`), shape (`border-radius`), and fill, border and shadow. A jump cut reads as a glitch. Use the project's motion tokens where it has them, else the quickest duration that still shows the change, and let reduced motion zero it. When one state change moves and recolours the same element, every property of it runs on the move's duration and curve. A short slide a tap or a click starts takes the curve with visible movement in its first frame, no big first jump, the smallest peak step per frame at 60Hz and a soft landing, such as `cubic-bezier(0.4, 0.4, 0.4, 1)`: `ease-out` jumps and `ease-in-out` pauses, then dashes. A value that follows a finger or the keyboard is set every frame with no transition: a retargeted transition overshoots and bounces. A height from `auto` to `auto` does not animate: give each state its own height, or set `interpolate-size: allow-keywords`.

## The composition rule

**A screen is composed from the project's component library, one treatment per group.** Before the first edit, read what the library offers for each control the screen needs: its manifest or Storybook index where it has one, else the component's file and its variants. Then:

- **A control the library has is never hand-rolled, and never restyled at the call site** for its edge, fill, radius, height or type: take a variant, or add the variant to the library. A call-site class is for placement only: a width, a margin, a grid cell.
- **The value controls of one bar share one edge, one fill and one height**: a text field, a select, and a menu or popover trigger that shows a label. Pick the variant that matches its neighbours in the bar, never each component's default. An icon-only button and the bar's primary action stand apart.
- **A boxed control keeps 4px from its bar's line, or sits flush on it**: take the control size that fits the bar, or the bar height that fits the control.
- **A joined group is one control**: one appearance for every part, the group's corner on its first and last part, and dimmed whole or not at all.
- **Boxes that stack take a gap, or join with square corners and one shared border**: two rounded boxes that touch show the ground as a notch.
- **A scroll bar sits on the edge of its window, its pane or its dialog**: the scroller spans that box's full width and runs to its top and bottom, and the content's cap and padding sit inside the scroller, never on a box around it, which leaves the bar short of the edge. A capped column pads the scroller to it, such as `px-[max(--spacing(6),calc((100cqw-var(--container-6xl))/2))]` under an `@container`.

## The pass, before any hand-back

1. **The matrix.** Every page the change renders, in light and in dark, on a fine pointer at desktop width and on a coarse one at phone width (the project's own phone mode where it has one, `--touch` always), and under reduced motion where the change adds motion; every state the spec names (open, hover, pressed, focus, disabled, invalid, picked). The `manual-test` skill's `references/browser.md` drives the browser.

   **The data is a row of the matrix too**, since a page fed only its sample values hides the box that cannot take a real one. At desktop and at phone width, on a fresh load each, run `look.stress(kind)` and then `look()`, for each kind: `unbroken` (one long word, the shape of a file name, a URL or a German compound), `long` (each text four times over) and `intl` (Vietnamese, CJK and emoji). It rewrites the page's data text in place, and leaves alone a control's own label and any text with no letter, such as an amount or a date.
2. **The probe**, one command per cell of the matrix, over the CDP port of your agent-browser session:

   ```bash
   P=~/.handbook/parts/testing/skills/ui-check/scripts
   agent-browser --session "$S" open about:blank
   PORT=$(agent-browser --session "$S" get cdp-url | sed 's|.*127.0.0.1:\([0-9]*\)/.*|\1|')
   node "$P"/cell.mjs "$PORT" <url> <out dir> desk-due --open "document.querySelector('button[popovertarget]').click()"
   node "$P"/cell.mjs "$PORT" <url> <out dir> phone-due --touch --open "..."          # 390×844, a real coarse pointer
   node "$P"/cell.mjs "$PORT" <url> <out dir> desk-dark --dark
   ```

   A cell sets the viewport, the scheme and the pointer, loads the page, runs the probe at rest, flips the scheme for the border band, runs the `--open` action with the motion read over its frames, its own probe and the diff against rest, saves `<tag>.json` and a screenshot per state, and prints one line per finding under its count; a `0` is a read of `count`, never a summary you wrote. A cell leaves the agent-browser session at the browser's defaults, whatever it was opened with: a 1280px viewport, the OS colour scheme and motion on. Before any screenshot or hand-run probe after a cell, set them back with `agent-browser --session "$S" set viewport <w> <h> [scale]` and `set media light|dark [reduced-motion]`. `--touch` emulates a phone over CDP (`mobile: true`, touch events, 390×844) so the page's own `(pointer: coarse)` rules apply; a cell without it reads a fine pointer whatever the width, so a page with no phone mode of its own and no `--touch` reports fine-pointer heights. For a state the `--open` action cannot reach, the probe runs by hand in the same session: `eval "$(cat "$P"/look.js)"`, then `look({ coarse })`, `look.capture(name)` and `look.diff(a, b)`, the state change and the second capture in separate evals; for motion, `look.watch(ms)` before the change (its eval returns once the first frames are recorded) and `look.motion()` after it, ahead of any `look()`, which finishes every running transition.

   `look()` reads the page as rendered and returns one line per miss with its `kind`, `severity` and `where`; `look.diff(a, b)` names each property that changed between two captures with no transition on it, a `display` or `overlay` change with no `allow-discrete`, and a border that reads stronger in `b` than in `a` (capture light, then dark). A capture across a scheme switch is judged for the border band only, a focus ring appears at once and is not judged, a box that only grew around a child that changed or appeared follows that child, a margin or an inset is read as its computed value, so an `auto` one never reads as a change while a declared change that moves nothing still does (Gecko, with no `computedStyleMap`, reads their resolved values), and an element mounted between the captures is a `note`, its entrance read by the frames. The state change and the second capture go in separate evals: a framework that re-renders in a microtask shows the old DOM to a capture in the same eval. The output is double-encoded JSON: parse it twice. Every `broken` line is fixed before the hand-back. Every `bad` line is fixed, or brought back to the user as one line with the measure and a recommendation; a line a spec rules otherwise is named with the spec line and stands. The probe reads the first pointer mode it is run in; run it in both.

   `look.motion()` reads the box of every painted element on each animation frame: a box that moves more than 2px in one frame while the frames either side stay calm (`snap`), an element that appears or vanishes whole and opaque in one frame (`pop`), and an open popover, menu or list whose top and bottom move as its height changes (`anchor-drift`). Boxes are read in content coordinates: the scroll of the window and of every pane that carries a box is added back, a fixed box stays in the window, and an anchored box moves with its anchor. So a scroll of the window or of an overflow pane, instant as a focus bringing a field into view or smooth, is no snap, while a box that jumps during one still is. A late frame is not judged, nor a sticky or an anchored box on the axis its scroller moves in that frame (Chrome reports an anchored box a frame behind the scroll), nor a frame painted under a view transition, whose snapshots the frames read; `look.diff` turns `no-transition` into a note when a view transition ran between its captures; on a page heavy enough to drop frames, `--watch <selector>` narrows the recorder to the region that changes. A list filtered as the user types snaps by design: name it and let it stand.
3. **The frames**, for every transition the change adds or moves:

   ```bash
   PORT=$(agent-browser --session "$S" get cdp-url | sed 's|.*127.0.0.1:\([0-9]*\)/.*|\1|')
   node "$P"/frames.mjs "$PORT" <url needle> <out dir> "<trigger js>" 1000 --crop "<selector of the box the mover travels in>"
   uv run "$P"/frames.py <out dir>
   ```

   `frames.py` also writes `contact.png`: a blank frame between an exit and an entrance, a hop on the way in and a mover sliced by a hard edge show there and in no number.

   The capture runs over CDP, with no window and no ffmpeg. The read says when the picture starts and stops changing, whether the whole change landed in one frame (a jump cut), where it stood still inside the motion (a pause, then a jump) and whether it moved back toward where it started (an overshoot or a bounce: a mover whose centre reverses along its travel, or a shape whose ink grows past both ends; two shapes cross-fading on one centre are named as a cross-fade, not a bounce). `--crop` cuts the read to that box in its end state, so it names the box the whole travel sits in (a mover's own end box reads only the last part of a move); without it a ground that changes under an opaque mover (a scrim fading under a sheet) reads as a small move back, which a per-frame sample of the property itself settles. The read can also miss or misname these, so look for them in `contact.png` and settle each with a per-frame sample of the property: a shape that overshoots on a dark card or inside a box that fits it, a faint mover's overshoot beside still ink in a large crop, a turn in place, which can read as a bounce, and a filled icon cross-fading in its own box, which can read as a move back.
4. **axe**: `agent-browser --session "$S" a11y --tags wcag2a,wcag2aa,wcag22aa` with each overlay open; text contrast, the viewport meta and the 24px target are its; a border or a ring has no axe rule, so the probe's `boundary-contrast` and `border-contrast` lines and the screenshot stand for them. On a page whose `html` or `body` is `overflow: hidden` and zero-height around absolute content, such as a desktop app's pill or HUD window, axe skips the text's contrast without a word ([axe-core #3996](https://github.com/dequelabs/axe-core/issues/3996), still open, in its `color-contrast-matches.js`): give `html` and `body` `height: 100%` by `eval` before the run, read its `incomplete` count as well as its violations, and reload before any screenshot.
5. **The screenshot read**, after the numbers: one shot per cell of the matrix at device scale 1, under 2,576px on the long edge, and one crop per changed region, and the `contact.png` of every transition; read them in pairs, before against after, light against dark, desktop against phone, with the checklist below, and report only what no number covered (a fill missing, a corner poking out, a hierarchy that reads wrong). Each changed screen is read beside its precedent's shot, at the same size and state, against [references/taste.md](references/taste.md), by a fresh tester or reviewer, never the builder. Never draw a grid on the shot: it makes the read worse. A tester reads them at `model: "opus"`.
6. **The phone.** Headless proves nothing about the soft keyboard (iOS Safari leaves the layout viewport alone and covers a fixed sheet), the rubber-band scroll, or Safari's paint. Name these in the reply as the checks the user runs on the phone, never as passes.
7. **The task walk**, on a change that adds a screen or changes a task's steps: a fresh agent walks each task and every state of the task table, by `references/usability.md`, with the table and the running app, never the code or the spec.
8. **The random walk**, on the same changes, for the paths no task takes: `uv run "$P"/walk.py <url> <out dir> --seed 1 --roundtrip` clicks, fills, goes back and reloads at random from the seed, and at every state it reaches checks for an uncaught page error, a console error, a new `broken` line from `look()`, a state with no control left, and, after a URL change, a reload that shows other headings. Each failure lands in `walk.json` cut to the fewest actions that still show it, with a screenshot; the same seed walks the same path, so a fix is re-checked on that seed. It exits 1 on any failure.

A tester's brief hands over the matrix, the commands and the pages, never the builder's counts or conclusions.

## The kit: WebKit, Gecko and the bite check

Import these from `~/.handbook/parts/testing/skills/ui-check/scripts/`; never copy them, or another item's probe, into an item folder. Only the cases are the item's own: a probe in its folder that imports the kit, and a `mutations.json`.

- **`engines/engines.mjs`** runs one case list in WebKit (Playwright) and in Gecko (Zen over geckodriver): `const d = await open("webkit" | "zen", { width, height })`, then `d.goto`, `d.js(expr)` or `d.js(fn, ...args)` (the args arrive as one array), `d.click`, `d.focus`, `d.press` (Playwright key names, `Meta+ArrowLeft` included), `d.type`, `d.shot(path)` (the full page), `d.close()`, and `d.version` for the record; `d.insert(text)` and `d.errors()` work in WebKit only. A `d.js` string is one expression, never statements. The viewport is the size asked in both, so Zen's tab sidebar no longer narrows the page. Install once per machine with `sh "$P"/engines/install.sh`, which pins playwright 1.64.1, selenium-webdriver 4.52.0 and geckodriver 0.37.1; run WebKit with `TMPDIR` set to the scratchpad. Chrome stays on `cell.mjs` and agent-browser.
- **`mutate.py`** proves each new check bites: `uv run "$P"/mutate.py <repo> <mutations.json> <test command...>` runs the tests once unchanged, stops with `BASELINE RED` if they fail, then applies one wrong value per run to a throwaway copy and prints `BITES`, `MISSED` or `SKIPPED` per mutation, or `OTHER` with the tests that failed when the run is red but not on `expect`, a renamed test or a wrong `expect`, or `TIMEOUT`, caught, when the run outlasts the unmutated run × 1.5 + 5 s and is stopped, so the test command must not replay a result cache or skip an up-to-date build (`turbo run test --force`, `make -B`, `tsc -b --force`; the copy leaves out `.turbo`, `.nx/cache`, `.nx/workspace-data` and `node_modules/.cache/turbo` and `nx`); it exits 1 while any mutation is neither `BITES` nor `TIMEOUT`. Each entry is `{"file", "old", "new", "expect"}`, where `old` occurs once in the file and `expect` is words of the failing test's name.

`node "$P"/engines/test_engines.mjs` and `uv run "$P"/test_mutate.py` are the kit's self-checks.

## Before the build: rule the look once

The look rules the spec does not carry are the rounds the user spends from the page. In the one ruling message before the build, list the `taste` rows below that apply to this component, each with a recommendation: the shape of a cell, the gap in a repeated set, the corner of a nested box, the border step in dark, the motion of each state change, a sheet's inset and corner. One message, one "go".

## A ruling from the page

- **Restate the reading in one line** in the user's terms before the measure: "the number centred in its cell". A short ruling with two readings ("50% faster") takes the likely one and names the other in the same line.
- **Measure before and after**, in both pointer modes and both schemes, and run the probe on each: a fix in one mode has broken the other, and a fix in one region shifts its neighbours.
- **Give the link** to the page on the port the user follows, with every claim about its look.
- **A box inside a zooming dialog measures scaled.** `getBoundingClientRect` includes an ancestor's `scale` and `offsetWidth` does not, so a position read with one and set in the other lands off its target while the zoom runs.

## The checklist

`broken` is fixed before any hand-back. `bad` is fixed, or brought back as one line with a recommendation. `taste` is ruled once, before the build.

| Check | Measure | Threshold | Tier |
| --- | --- | --- | --- |
| The page scrolls sideways | `look`: `page-overflow` | none, at 390 and at 320px | broken |
| Content cut by a box, or hanging past the window | `look`: `clipped`; `offscreen` for the window edge | none, unless the spec clips it on purpose | clipped text broken, else bad |
| Text contrast | axe `color-contrast` | 4.5:1; 3:1 from 24px, or 18.66px bold | broken |
| A text control's boundary, its border or its fill | `look`: `boundary-contrast`; a pixel read for a custom control | 3:1 against the surface, or the step the spec accepts | bad |
| Target size | `look`: `tap-target` | 24×24 CSS px, or spaced so no other target sits inside its 24px circle; 44×44 on a touch screen; a box that takes focus only to scroll by its keys is no target | broken when crowded; bad when spaced or under 44 on touch |
| A toast or a status layer painted over a control | `look`: `covered-control`, read at the control's centre and inset corners; a layer with `pointer-events: none` is not seen | no point covered while the layer shows | broken when whole (WCAG 2.4.11), else bad |
| A control under an open popover that Tab can still reach | `look`: `covered-tabbable` names the control; Tab through to confirm | Tab never lands on it; a modal makes the page inert | bad; broken once Tab lands on it |
| Focus visible on every tabbable element | Tab through, shoot focused and unfocused | a visible change, 2px of ring at least | broken |
| The background scrolls behind a modal sheet | read `scrollTop` before and after a drag on the scrim | unchanged; `overscroll-behavior: contain` on the sheet | broken |
| The focused input sits under the phone keyboard | the user's phone; `visualViewport` on Android Chrome | the input above the keyboard | broken |
| A cell the spec makes square, a fill the spec names | rect; `background-color` and a centre pixel | as the spec | broken |
| Text off its centre | `look`: `off-centre` | 1px; a hidden input before the text takes no gap | bad; broken from 2px |
| Uneven gaps in a repeated set | `look`: `uneven-gaps`, `uneven-sizes` | equal within 1px | bad |
| Rows off a shared left edge | `look`: `misaligned-edges` | equal within 1px | bad |
| A nested corner not concentric | `look`: `radius-nesting` | inner = outer − inset, floored at 0 | bad |
| The value controls of one bar drawn more than one way: a text field, a select, a menu or popover trigger with a label | `look`: `mixed-controls` names each control's edge, fill and height | one edge colour, one fill and one height per bar, within 1px; a field drawn by its wrapper is read at the wrapper; an icon-only trigger, an action button and a button that opens a dialog are not judged | bad |
| A boxed control too tall for its bar | `look`: `cramped` | 4px from the bar's line, or flush on it, a tab as any other control; a bar drawn at opacity 0 is not judged | bad |
| Rounded boxes that touch, drawn by a fill or by a border | `look`: `notch` | a gap, or square corners where they meet | bad |
| A joined group, filled or outlined, that starts rounded and stops square | `look`: `joined-end` | the group's corner on its first and its last part; a rounded ancestor that clips the end rounds it | bad |
| A joined group dimmed in part | `look`: `joined-strength` | one opacity for every part | bad |
| A border stronger in dark than in light | `look.diff(light, dark)`: `border-contrast` | at or under its light contrast | bad |
| A card inside a card | `look`: `card-in-card`; a list row, lit or not, is no card | the inner box drops its edge and fill, or takes the outer card's colour | bad |
| A card with one thick edge bar | `look`: `edge-bar` | one even border, or none | bad |
| A box padded more at its top than at its bottom, or the reverse | `look`: `padding-asymmetry` | equal within 1px | bad |
| Boxed elements on one line at different heights, a control among them | `look`: `uneven-heights` | one height within 1px; a bar of value controls only is read by `mixed-controls` | bad |
| The buttons of one bar with different corners, or of one fill with different edges | `look`: `sibling-drift`; the parts of a joined group are one button | one corner; one edge per fill | bad |
| A scroller short of its frame's edge | `look`: `scrollbar-inset`, on a scroller that draws no box of its own; a scroller framed by the window is read only when it is at least half the window's height | flush with the window, the dialog or the painted pane, on each side no sibling holds | bad |
| A label in lowercase, or in all caps | `look`: `lowercase-label`, `all-caps` | a capital first; no caps run | bad |
| A one-line control wrapping | `look`: `wrapped` | one line; the box as wide as its label | bad |
| A list filter for a field its table does not show | the page's filters against its columns | a filter only for a shown column; a column that leaves takes its filter with it, or moves it to the child page that shows it | bad |
| A state change with no transition on a property that changed | `look.diff`: `no-transition` | every changed property transitions; `display` and `overlay` with `allow-discrete`; an inherited `color`, `font-size` or `visibility` equal to its parent's moves with the parent, and an underline in `currentColor` moves with its `color` | bad |
| A sheet or a panel transitioning `height`, `width`, `top` or `left` | computed `transition-property`; the frames | `translate`, `transform`, `opacity` only; never `all` | bad |
| A tap-driven move that pauses, then jumps | the frames: a still gap over 100ms inside the motion, or `ease-in`/`ease-in-out` | front-loaded, within a frame or two of the tap | bad |
| A short tap-driven slide that jumps in its first frame | the frames; `ease-out` | movement in the first frame, no big first jump, the smallest peak step, a soft landing | bad |
| One element that moves and recolours on different timings in one state change | computed `transition-duration` and `transition-timing-function` per property | every property on the move's duration and curve | bad |
| A control's motion over 400ms | the frames; computed duration | 150 to 300ms reads as responsive; a sheet up to 500ms | bad above 400ms |
| A box that jumps inside the motion | `look.motion`: `snap` | no move over 2px in one frame between calm frames, unless it follows typing | bad |
| An element that pops in or out | `look.motion`: `pop` | an entrance and an exit that transition; mounted until its exit ends | bad |
| An open popover or list that re-centres as its content changes | `look.motion`: `anchor-drift` | the edge it opened from holds | bad |
| A blank frame where one thing replaces another | `contact.png` | the replacement arrives as the old leaves | bad |
| A loop (a spinner, a shimmer, a marquee) with a seam | the frames over one period | the last frame of a cycle matches the first | bad |
| A value that follows a finger or the keyboard with a transition | the frames: a move back after settling | set every frame, no transition | broken |
| Hover fill sticking after a tap | tap under touch emulation, read the fill | none; hover under `(hover: hover)` or a fine pointer | bad |
| An input under 16px on the phone | computed `font-size` at 390px | 16px | bad |
| Sentence case or title case; exit easing; a sheet's inset and corner; the scrim's alpha; the dark border step; the ring width; the spacing grid | the spec | one style per element kind | taste |

`uv run "$P"/test_look.py` proves on the dirty fixtures, the `d-` rows of `fixtures/compose.html` among them, that the probe finds each kind of problem, that `look.diff` names a change with no transition, and that `cell.mjs` and `look.motion` name a `snap`, a `pop` and an `anchor-drift`; `uv run "$P"/test_frames.py` proves the motion read and the contact sheet on synthetic frames and on `fixtures/crossfade`, a toggle's two icons cross-fading.
