---
type: Known Issues
---
# Work board — known issues

This page is the list of gaps the work board ships with by decision, each with what it costs and what closes it.

| Gap | What it costs | What closes it |
| --- | --- | --- |
| The page keeps the look of the markdown board's template, whose `ui-check` pass reports `bad` lines: the detail dialog opens with no transition, the search and topic controls' borders read 1.47:1 against the surface, the switches and the copy buttons are under 44 px on a touch screen. Decided on 2026-11-04. | A look fault a person meets on the page, none of them `broken`. | A look item on the topic that fixes the template once, with the `ui-check` pass as its proof. |
| A log line migrated from a markdown board whose status word was free text (`built locally on …`, `review (reviewer): …`) has an empty status and the line kept whole in its note. Decided on 2026-11-04. | `find` still matches the words; `show` prints the line as it was; nothing filters on it. | Nothing; it is the record as it was written. |
