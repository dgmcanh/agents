# The checklist

Run it before you report done on any doc or any draft that leaves the machine, and while you review one. Each item names the rule that owns it.

| Check | Grep or test | Rule |
| --- | --- | --- |
| Justification clause | `because`, `so that`, `since`, `the reason is`, `rather than` — delete the clause and re-read; same claim means it stays deleted | Facts only |
| Traceability tag | `(from AC`, `(per <ticket key>`, `(covers`, `(accept ` | Facts only |
| Self-justifying preamble | a "How to read this page" or "Why this doc exists" block | Facts only |
| Hedge or open question | `TBD`, `to be confirmed`, `still open`, `probably`, `seems to`, `unclear whether`, `assumed to`, `open-questions`, a question id | Open questions |
| Sync state outside its log | a source table, page ids, ticket lists or `re-checked` prose in a doc that is not `sync-log.md` | Upstream sync state |
| Wrong reference direction | a `technical-specs` doc linking `development`, `testing` or `how-to`; any higher group naming a lower one | Reference direction |
| Wrong doc kind | name the question each section answers; a section answering a different one than its doc | One purpose per doc |
| Term paraphrased away | a generic stand-in, an invented synonym, the same thing under two names, a gloss missing or repeated | Plain English |
| Counted claim | `seven properties` — count the bullets under it | Plain English |
| Broken opening or summary | no `This page is a ...`, a missing one-line summary, a `One-line:` or `Summary:` label | How a doc is laid out |
| Hard-wrapped prose | a mid-paragraph newline | How a doc is laid out |
| Untypeable character | `§` and friends | How a doc is laid out |
| Broken inbound link | grep the topic for the old file name after a move or rename | Links |
| Missing findings header | no `Status:` line, no Validity check section | Keeping findings fresh |
| Local reference in outbound text | a local path, a `docs/` link, a local-env detail or a scratchpad note in a PR body, a ticket or an issue | Anything that leaves this machine |
