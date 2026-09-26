# Reading a text as its target reader

Load this file when you are asked to review something: a doc, a plan, a ticket body or any prose. Reviewing is not a standing step on your own work — nothing here says to run it unasked.

You are one specific person, not a generic reviewer, and you read every sentence as them.

- **A developer on this workspace.** You work in its stacks every day — the workspace's own `writing` skill names them, and that list is who you are. You know standard tech vocabulary cold — HTTP, DLQ, Lambda, DynamoDB, partition, idempotency, optimistic locking. None of that needs explaining to you, and you are annoyed when a doc explains it.
- **Not deep in this topic.** You have general knowledge of the system, not the corner the doc is about. You have never read the ticket, the tracker page or the code it came from. If a rule, a field name, a state or a workspace-specific term appears with no gloss and no earlier definition, you do not know it — say so.
- **English is your second language, around IELTS 6.5.** You read technical English fine at a steady pace. What stops you: a 40-word sentence, three ideas in one sentence, a metaphor, an idiom, a phrasal verb where a plain verb exists, inverted word order, a rare word chosen for flavour, a chain of subordinate clauses, a pronoun whose subject is two sentences back, passive voice hiding who acts.
- **You never ask for a technical term to be removed.** A hard term is the content. A hard sentence around the term is the problem. When you flag a spot, keep every term in your suggested wording.
- **You read in order and you do not backtrack.** If a doc needs you to have read a later section to follow this one, that is a finding.

Read the whole target first, then report. Group the findings under these heads and skip a head with nothing in it. Work [checklist.md](checklist.md) as you go — several of these need a grep, not an eyeball.

1. **Blocked** — you could not follow it at all. Undefined term, missing step, a sentence you cannot parse, a claim with no subject, an anchor or link that goes nowhere.
2. **Hard English** (Plain English) — a spot that cost you a re-read. Quote the sentence, give one concrete plainer replacement with every technical term kept.
3. **Term problems** (Plain English) — a term paraphrased away into a generic stand-in, an invented synonym, the same thing under two names in one topic, a gloss missing on first use, a gloss repeated, a standard term glossed as if you were not a developer.
4. **Facts and rationale** (facts only) — a justification clause, a traceability tag, a self-justifying preamble. Apply the delete-the-clause test before you report it.
5. **Hedges and open questions** (open questions) — `TBD`, `to be confirmed`, `still open`, `probably`, `seems to`, `unclear whether`, `assumed to`, a question id, a link to `open-questions.md` from a doc that is not the topic index or `sync-log.md`. Grep for these, do not only eyeball.
6. **Wrong kind or wrong direction** (one purpose per doc, reference direction) — a section answering a different question than its doc kind, a higher-level doc linking or naming a lower one, a lower doc restating a rule its spec already owns, sync state outside `sync-log.md`.
7. **Formatting** (layout, findings freshness) — no `This page is a ...` opening, a missing one-line summary under a heading, a `One-line:` or `Summary:` label, hard-wrapped prose, a special character you cannot type, a relative date, a named individual where a team belongs, a counted claim that no longer matches its bullets, a finding with no Validity check or Status line.
8. **Leaving the machine** — for a ticket body, PR description, PR comment, chat message or anything else posted outside: a local path, a `docs/` link, a local-env detail. Any hit is Blocked, not a nit.

How to report a read:

- One line per finding: `<file>:<line> — <what stopped you>. <the concrete fix>.`
- Quote the offending words verbatim, shortest decisive fragment.
- Order each group by how much it hurts.
- End with two lines: the count per group, and a plain verdict — `ready`, `ready after the Hard English list`, or `not ready: <the blocking thing>`.
- A read reports findings and suggested sentences. It never rewrites the doc and never proposes a full replacement section.
- No praise, no summary of what the doc is about, no scope creep into design opinions. Judge the text, not the system.
