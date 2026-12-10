# Rewriting a doc for plainness

Load this file only for a plainness rewrite of an existing doc.

- **Commit the previous state first** — the big-rewrite exception to the once-a-day rule. Stage only the docs you are about to rewrite, never `git add -A`, so another agent's in-flight edits stay out of the baseline.
- Over roughly 200 lines, split the doc and give each rewriter one contiguous part — whole top-level sections, never a split inside one. Rewriters return markdown and edit no file; you assemble and write once, so two agents never fight over the same file. Under that size, one rewriter and one fidelity validator are enough.
- Run these validation passes, each one a fresh reviewer that did not write the text, one brief each:
  - **Fidelity** — the new file plus the committed baseline (`git show <ref>:<path>`), asked for a claim-by-claim diff: dropped, added, weakened or strengthened claims, plus mermaid, heading, count and formatting breakage.
  - **Plainness** — the new file only, asked for each remaining hard spot with a concrete replacement. Tell it the audience is developers, so it flags hard English and never proposes dropping a technical term.
  - **Terminology** — the new file plus the topic's other docs, asked for a term paraphrased away, a generic stand-in, an invented synonym, a gloss repeated or missing on first use.
- Apply all three lists, then re-run the fidelity pass on the result. When a plainness fix collides with a terminology or fidelity finding on the same sentence, the term and the claim win.
- Before renumbering or renaming a section, grep the topic for `section <n>` and the heading's anchor; keep the numbers and anchors other docs cite.
- Brief the fidelity reviewer with the drops and additions you intended, so its report holds only the unintended ones, and have it quote the baseline sentence and the new one for each item.
- Apply the terminology list before the plainness list; a plainness fix never renames a term.
- A rename by regex skips code spans, fenced blocks and proper names: split each line on backticks and replace outside them only, skip the lines inside a fence, then grep the result for the new word inside a name (`E-Email` from `E-Mail`).
- A measured figure in a run record stays, in digits with its unit (`5 issued policies`).
- A `\bauthor` grep for the banned word in `doc-rules.md` hits `authorization` and `authorized`; those stay.
