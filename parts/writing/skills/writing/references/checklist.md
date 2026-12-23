# The checklist

Run it before you report done on any doc or any draft that leaves the machine, and while you review one. Each item names the rule that owns it.

| Check | Grep or test | Rule |
| --- | --- | --- |
| Justification clause | `because`, `so that`, `since`, `the reason is`, `rather than` — delete the clause and re-read; same claim means it stays deleted. A question's why and what each answer changes stay | Facts only |
| Traceability tag | `(from AC`, `(per <ticket key>`, `(covers`, `(accept ` | Facts only |
| Self-justifying preamble | a "How to read this page" or "Why this doc exists" block | Facts only |
| Hedge or open question | `TBD`, `to be confirmed`, `still open`, `probably`, `seems to`, `unclear whether`, `assumed to`, `open-questions`, a question id | Open questions |
| Sync state outside its log | a source table, page ids, ticket lists or `re-checked` prose in a doc that is not `sync-log.md` | Upstream sync state |
| Wrong reference direction | a `technical-specs/` doc linking `development/`, `testing/` or `how-to/`; any higher group naming a lower one | Reference direction |
| Wrong doc kind | name the question each section answers; a section answering a different one than its doc | One purpose per doc |
| Code detail in a spec | in `technical-specs/` and `business-specs/`: a source file name, `:<line>`, a function, prop or constant name, `px`, `ms`, a library version, a "Files" or "Props" section — a refactor that keeps the design makes it false | A spec stays high level |
| Term paraphrased away | a generic stand-in, an invented synonym, the same thing under two names, a gloss missing or repeated | Plain English |
| Counted claim | `seven properties` — count the bullets under it | Plain English |
| Broken opening or summary | no `This page is a ...`, a missing one-line summary, a `One-line:` or `Summary:` label | How a doc is laid out |
| Hard-wrapped prose | a mid-paragraph newline | How a doc is laid out |
| Untypeable character | `§` and friends | How a doc is laid out |
| Broken inbound link | grep the topic for the old file name after a move or rename | Links |
| Missing findings header | no `Status:` line, no Validity check section | Keeping findings fresh |
| Who-and-when tag in a rule | `(<person>, <date>)`, `as <person> asked`, a dated figure from one run, the story of the incident — in a `CLAUDE.md`, a skill or a rules file | Writing a rule for agents |
| Restated fact | the same claim in a second section, doc, summary or gotcha list; keep the owner's copy and link the rest | Concise |
| Dropped qualifier | after a shortening rewrite, diff the previous version claim by claim for a lost `only`, `always`, a type, a default, a scope | Concise |
| Prose where a table fits | a run of bullets or sentences that each give the same attributes of different things | Concise |
| No picture before the detail | a doc for a newcomer that opens with detail and no whole-path diagram or list | Concise |
| Invented example | an example value not taken from a real file, message or command | Concise |
| Measured number in words | `five policies` for a run result; write the digits with the unit | Plain English |
| Rename damage | after a regex rename, grep code spans, fenced blocks and proper names for the new word | Rewriting for plainness |
| Answer not first | the first sentence of a message, comment, ticket or PR body is a greeting, context or the method, not the answer, the verdict or the ask | Every text a person reads |
| Long sentence | an instruction over 20 words, or a description over 25, that would lose no condition when split | Sentences follow ASD-STE100 |
| Fragment | in a message, comment, ticket or PR body: a prose sentence with no verb, or with its articles and linking words dropped (`Pool reuses conn. No handshake.`); a heading, a label, a table cell or code is not a sentence | Sentences follow ASD-STE100 |
| Unglossed shorthand | in a message, comment, ticket or PR body: a range, a code, an id prefix or a label the text made up (`v1 to v17`, `MD07`, `class A`) with no plain gloss where it first appears | Every text a person reads |
| Question with no why | in a message, comment, ticket or PR body: a question to the reader that does not say why it is asked and what each answer changes | Every text a person reads |
| Table with no lead line | in a message, comment, ticket or PR body: a table or a list with no line above it saying what it shows | Every text a person reads |
| Local reference in outbound text | a local path, a `docs/` link, a local-env detail or a scratchpad note in a PR body, a ticket or an issue | Anything that leaves this machine |
| Fix in an investigation reply | a fix option, `if <they> want`, `I'd start with` in a reply that answers why something happened | Writing a chat message |
| Dropped topic paraphrased back | after "don't mention X": X's idea, its numbers or a rewording of it still in the text | Writing a chat message |
