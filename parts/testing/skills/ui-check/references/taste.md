# Taste: the look rules the user has ruled from the page

These are the look rules a spec rarely carries and the user has corrected from a rendered page, across apps and sessions. Read them before the first edit of a screen, after naming its precedent (`SKILL.md`, "The precedent rule"). Where `look()` measures a rule, its kind is named; the rest are read on the screenshot. A spec line or a ruling in the project's decision log wins over a line here; name it in the hand-back.

## Less chrome

- **Content sits on its surface.** A page or a pane that shows one list, one flow or one editor shows it bare, and no section heading repeats the tab's name. Which containers a screen may add at all is `usability.md`'s "Every container serves a task".
- **No card in a card.** A box inside a card drops its own edge and fill, or takes the outer card's colour role: a fold inside a success alert is a success fold. `card-in-card`
- **A box that fills its pane has no frame**: an editor, a table or a list edge to edge in its pane takes no border, no radius and no focus ring of its own.
- **A dialog is one surface**: no banded header or footer split off by a rule or a fill.
- **A card takes one even border, or none.** Its colour goes on the label, an icon or the fill, never on one thick edge. `edge-bar`

## Siblings

- **A new control copies the one beside it**: the same size step, corner, edge and hover fill as the nearest control of its kind on the screen, then the same control in the sister apps on the same library. `sibling-drift`, `mixed-controls`
- **A child takes its parent's colour role**: a button in a coloured card, a fold in a coloured alert, a hover fill inside a header band.
- **Panels and the controls inside them share their corner family**: an input box in a panel takes the panel's corner, less the inset.
- **A modal of a kind is one size across the apps**: a settings or detail modal copies the size and the open and close motion of the same modal in the sister apps.

## Spacing

- **The text and icons of one surface start on one left edge and end on one right edge**: a title, the filters, a table's first and last column, a row's action icon, measured on the text's and the icon's own boxes. A hover fill may reach past the edge; the content stays on it. `misaligned-edges` reads the left edge of stacked rows; the rest is measured by hand.
- **A box pads its top and its bottom the same.** `padding-asymmetry`
- **Boxed elements on one line share one height.** `uneven-heights`
- **Rows of one list share their inset**, and a card placed among those rows takes the rows' inset.
- **Items in a title bar sit on the bar's centre line.**
- **A scroll bar runs the full height of its window, pane or dialog**: no padding between the scroller and the frame. `scrollbar-inset`

## Weight

- **A count, a badge or an icon beside a title is drawn at the label size of its row**, never a display size; when in doubt, take the smaller step.
- **A crowded bar takes plain or ghost variants for everything but its primary action**, and the primary stays visible.
- **A row that must stand out takes the list's colour variant for its row**, never custom styles; when that still reads wrong, it reads like its neighbours.

## Motion

- **Every state change that a person causes moves**, tabs included: a tab's content slides along the axis the tabs run.
- **An overlay's content enters and leaves with its overlay**, in the same frames, in every engine.
- **A report of a flicker or a jump is fixed in the bad frame**, keeping the motion. Removing a transition is the user's call.

## Code

- **A look comes from the library's variant, size step or token**, never a value written at the call site where the library has one.
- **New CSS wins by its selector or its layer**, never by `!important`.
- **An icon is a component of the icon set the app already imports**, never an SVG drawn by hand or a second set.

## A new direction

- **A visual direction with no precedent starts as options**: an app icon, a new app's look, or a screen kind the apps do not have yet. Show 3 or 4 distinct directions side by side at their real size (for an icon, beside sibling icons at Dock size, light and dark), and build nothing until one is picked. A screen with a precedent takes no options: it copies the precedent.
