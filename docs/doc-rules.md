---
type: Agent Rulebook
---
# Doc rules

This page is the rulebook for every doc under `docs/`. The topic index is the workspace's own `docs/README.md`.

Read before adding or moving anything under `docs/`.

A workspace's own `docs/agents/doc-rules.md` points here and adds only what is that workspace's own: its upstream sources, its trackers, and how its `docs/` folder is committed.

## The high-level rule — one purpose per doc

Applies to every doc, in every topic, no exception. **A doc carries only the content its kind is for.** Material of another kind moves to that kind's doc and gets linked — never mixed in, not even as a short aside. Each kind answers one question:

| Folder | Answers | Holds | The test |
| --- | --- | --- | --- |
| `business-specs/` | **What** | Settled product rules — the rule as the product states it, and the acceptance checklist of what the build has to make demonstrable. It is the source of truth for every settled product rule. | Still true if we rewrote the implementation. |
| `technical-specs/` | **How** | Settled internal design — architecture, data model, interfaces, config shapes. | Ours, settled, and it changes when the design does. |
| `references/` | — | Existing unchanged externals: third-party API references, vendor docs, external standards. Name it `<tool>-reference.md`. | True even if none of our projects existed; an upstream release is what makes it stale. |
| `development/` | **When** | The record kept while building — scope, phases, delivery plan and build order, design-ruling log. | It changes when the plan changes, not when the design does. |
| `findings/` | **Why** | Why something behaves as it does — bug notes, root causes, gotchas, code surveys. Dated. | Its spine is Symptom / Root cause / Fix. |
| `how-to/` | — | Task runbooks: ordered steps to get a result. | A reader follows it start to finish. |
| `testing/` | — | Test plans and run records — case table (# / Action / Expected / Source / Result / Evidence) plus pass/fail. | Its whole purpose is proving one change works. |
| `artifacts/` | — | Non-md assets a doc needs to make its point (SQL, XML, a diagram source, a prompt, a script) — per-kind subfolder when many. Never run evidence: that lives in the board item's `artifacts/evidence/`. | Not a markdown file. |

- **Testing results record an outcome** — not a spec, not a reference, not a finding. They are the one exception to one-question-per-kind. The run record goes in the topic's `testing/`; the evidence it cites (logs, screenshots, payloads, saved inputs and outputs) goes in the board item's `artifacts/evidence/` folder (`.workspace/board/<topic>/…/<id>/artifacts/evidence/`, the item folder of the `board` skill's layout, the run-files rule in `rules.md`), and the record links it there. Never under `docs/`: a `docs/` artifact is a thing a doc needs to make its point, not the proof of a run. They belong to whoever proved the run.
- **Every kind carries only what is settled.** Anything undecided is a row in the topic's `open-questions.md` and appears in no doc of any kind — never hedged prose ("probably", "seems to", "TBD"), never a link to the register. Rule in "Open questions" below.
- **A finding that merely ends with a verification stays in `findings/`** — even with a small case table. The test proves the fix; it is not the point of the doc.
- **The mixed-doc test**: name the question each section answers. A section answering a different question than its doc is in the wrong file — cut it, move it, link it.
- **The settled folders split by what makes each one stale.** Design rulings, the decision log, the delivery plan, the build order and the phase and story breakdowns go to `development`. The architecture, data model, interfaces and configuration shapes stay in `technical-specs`. The acceptance checklist of what has to work goes to `business-specs`, whatever the size of the topic. Split `development` off only once the build docs are big enough to crowd the design docs; a small topic keeps its design in `technical-specs`.
- **Where a work item stands lives on its board item or its tracker ticket, never in a doc.** No count of built or open items, no built-or-left table, no register of open tickets: link the ticket, the epic, the tracker query or the board item, since a copy in a doc goes stale the day the ticket moves. A dated event, such as `Closed Won't Do on 2026-08-09`, is history and stays.

## Frontmatter — Open Knowledge Format

Every `.md` file under `docs/` opens with a YAML frontmatter block. The format is the Open Knowledge Format (OKF) version 0.2, specified at <https://github.com/GoogleCloudPlatform/open-knowledge-format/blob/main/SPEC.md>. It gives an agent the kind of a doc before it reads a line of the body.

One key:

```yaml
---
type: Finding
---
```

- **`type` is required and comes from the table below.** It names the doc's kind. A doc with no `type`, or an empty one, is not a valid OKF document, and `type` is the whole of what OKF requires.
- **No other keys.** Not a title, not a description, not a date, not a ticket key, not a status, not a tag list. OKF recommends `title` and `description`, and a consumer must not reject a doc that omits them, so here they are omitted: the `# ` heading is the title and the opening `This page is a ...` line is the description, both already in the body, and a copy of either in the frontmatter is a second place to edit that nothing keeps in step. The same test kills every other key — name the body section or the register that owns the value, and stop.
- **A value with a space in it needs no quotes**, and a `type` value never contains a colon or a `#`, so none of them are quoted.

| Folder or file name | `type` |
| --- | --- |
| `business-specs/` | `Business Spec` |
| `technical-specs/` | `Technical Spec` |
| `references/` | `Reference` |
| `development/` | `Development Plan` |
| `development/stories/` | `Story` |
| `findings/` | `Finding` |
| `how-to/` | `How-To` |
| `testing/` | `Test Run` |
| `artifacts/` | `Artifact Note` |
| `docs/README.md`, the index of the whole folder | `Bundle Index` |
| a topic's `README.md` or `INDEX.md` | `Topic Index` |
| `glossary.md` | `Glossary` |
| `open-questions.md` | `Open Questions` |
| `sync-log.md` | `Sync Log` |
| `known-issues.md` | `Known Issues` |
| `todo.md` | `Todo` |
| a rulebook for agents, like this file | `Agent Rulebook` |
| any other page written for agents | `Agent Guide` |

- **A workspace adds a `type` for a kind of doc this table does not name**, in its own `docs/agents/doc-rules.md`, and picks a value that reads as the kind: `Flow Spec`, `Tech Debt Audit`. Reuse an existing value before inventing one, and never rename a value in use.
- **`docs/README.md` is the bundle index** and is the one file that also carries `okf_version: "0.2"`, as its first key. OKF reserves the file names `index.md` and `log.md` for a directory listing and an update log; `docs/` uses neither, so no file under it may take those two names.
- **The check, before you finish**: `find docs -name '*.md' -exec sh -c 'head -1 "$1" | grep -q "^---$" || echo "no frontmatter: $1"' _ {} \;` then `grep -RL '^type: ' --include='*.md' docs`. Both print nothing when every doc conforms. Use `grep -R`, not `-r`: `-r` skips a symlinked file, so a `docs/` folder that symlinks a doc in from elsewhere passes the check while the real file behind the link carries no frontmatter.

## Who reads a doc

The body of a doc is written for a developer and for an agent, and it serves each of them. A developer reads a topic in order, so the terms are already known when the next doc starts. An agent opens one doc from a search, reads that file alone, and never sees the rest of the topic.

- **A doc stands on its own.** What a reader needs to act on it is in the file or one link away. Never `as covered above` pointing outside the file.
- **Name the file when you point at another doc, never its position.** Write `the run store, defined in <link to 1-architecture.md>`, not `the doc before this one` or `the previous spec`. Pointing at a section of the same file is unaffected.
- **The agent reader is why a topic keeps a `glossary.md`**, in the glossary section below.

## Facts only — no rationale, no traceability tags

A doc states what is true. It never argues for what it states. Applies to every kind and every topic under `docs/`, no exception. A rule file for agents (`rules.md`, a `CLAUDE.md`, a `SKILL.md`, this page) keeps the no-tag rule and follows `skills/writing/references/rules-for-agents.md` for reasons.

- **The test.** Delete the clause and read the sentence again. Same claim, still complete? It was rationale — it stays deleted. Lost a number, a name, a condition or an ordering? It was a fact — keep it, as its own sentence. `The sweep runs every 15 minutes, because a shorter interval costs more than the latency saves` becomes `The sweep runs every 15 minutes.`
- **Grep for the clause**: `because`, `so that`, `since`, `the reason is`, `which means we`, `rather than X because`, `X is a different case from Y`. Then run the test on each hit.
- **No traceability tags.** A trailing marker naming what a line serves or came from is banned: `(accept 9)`, `(from AC 3)`, `(covers requirement 5)`. Same for a "why this item exists" column in a table.
- **No self-justifying preamble.** A "How to read this page" or "Why this doc exists" block that explains the structure, defends the split from another doc, or tells the reader what nothing here means. Keep the one-line "This page is a ..." summary and delete the rest.
- **`findings/` is not an exception, it is the other direction.** A finding explains why the **system** behaves as it does — that root cause is a verified fact. Banned rationale is why **we** wrote, chose or structured something.

## Plain English — how a doc reads

**Target audience: developers who are non-native English speakers.** So the English is simple and the technical content is not. Write for a developer who knows software and knows this workspace's system, and who reads English as a second language: **simple words, short sentences, one idea per sentence, active voice** — and never a word of precision traded away for it. A non-technical reader reads the topic `README.md` and the one-line summary under each heading, so those two stay jargon-free; the body below them is written for the developer. This section holds the full rule. A workspace that also applies it outside `docs/` carries the one-line version in its own `CLAUDE.md`.

- **Technical words are the content — use them.** Name the real thing in the real vocabulary: `event source mapping`, `optimistic locking`, `idempotency key`, `partition`, `snapshot`, `guarded transaction`, `terminal state`, `DLQ`. Plain English is the sentence around the term, never a replacement for it. A doc that says `the part that keeps track of things` instead of `the run store` is not simpler, it is wrong.
- **Never paraphrase a term away.** If the system, a spec, the code or a ticket calls it X, the doc calls it X: no invented synonym (`two-layer resolution`, not `merges the two config layers`), no generic stand-in (`the run store`, not `the storage part`), no renaming an identifier to read nicer.
- **Standard terms need no explanation** — Kafka, partition, Lambda, DynamoDB, HTTP, DLQ, idempotency. Assume a developer. The test: a term is standard if a reader can look it up in vendor or language documentation. If the only place it is defined is our code, our config, a ticket or this design, it is ours, so gloss it once.
- **Gloss it once per topic, not once per doc** — in a numbered set the earliest doc that needs the term defines it and the later ones just use it, per the sequential-docs rule below.
- **Gloss a hard term once, inline, in four words or so.** `rehydrates the actor, that is, it rebuilds the state machine from the stored snapshot`. First use in the doc only, then use the bare term everywhere after. Do not gloss twice, and keep the glossary out of the doc — the topic's `glossary.md` holds it.
- **One idea per sentence.** A sentence packing three ideas becomes three sentences. Say who does what: `the engine drops the answer`, not `the answer is dropped`.
- **No metaphor, no inverted word order.** The test: if the meaning of a phrase does not follow from the plain dictionary meaning of its words, replace it with the plain thing. Phrases to kill, as an example set: `falls out of the keys`, `the only way in`, `a visible resting place`, `one lap of the loop`, `before anything real meets it`, `the parts stop composing`. This is about the prose around the terms; it is never a licence to drop a term.
- **Same word for the same thing, every time.** Domain vocabulary is shared across a topic's docs: if a spec says `parked`, do not switch to `on hold` mid-doc to sound simpler.
- **Banned word: `author`, in every form.** `author` and `authors` become `whoever writes it` or the role that writes it; `authored` becomes `written`; `authoring` becomes `writing`; `author-time` becomes `creation-time`, which pairs with `load-time`, and `load-time` is unchanged. The grep is `\bauthor` case-insensitive, minus these carve-outs, which stay exactly as they are: any word starting `authoris`, `authoriz` or `authorit`, and any identifier the system already spells that way — a vendor field, a database column, a config key, a state name — which the "never paraphrase a term away" rule above keeps.
- **Do not count the things you are about to name.** Write `the routes`, not `the five routes`; `the items`, not `the 6 items`; `bugs found so far`, not `15 bugs found`. The reader counts the list; the number in the sentence only goes stale. It goes stale the moment anybody adds a route, and then the doc is wrong about something it did not need to say. Same for `both`, `a pair of`, `a handful of`, and for a count in a heading or a summary line. A hook refuses a markdown write that does it and re-reads a file a shell command wrote, so the phrase has to go, not the tool: `hooks/no-counting.py` in the shared agents folder holds the pattern, a number word or `the <digits>` before a noun a doc lists things by, and a figure written in digits with its unit passes.
- **The number stays when it is the fact itself.** A measured figure (`0.5 RCU`, `66s cold start`, `2,677 policies`), a version, a limit, a port, an id, a quantity a reader acts on. The test: if the number came from a measurement, a spec or a system, keep it; if you got it by counting your own bullets, drop it.
- **A count you do keep must match what follows it.** After any edit, re-check every `four kinds`, `three steps`, `both services` still standing against the list under it.
- **Do not weaken or strengthen a claim while simplifying.** `cannot infer` is not `cannot work out`; `no simulator is needed` is not `no simulator exists`; `partitions the topics` is not `decides the topic partition`. When the simpler wording changes the claim, keep the harder wording.
- **Leave the machine-read parts alone**: mermaid blocks, code fences, YAML frontmatter, heading text and numbering (anchors other docs link to).

**A worked example sits in [plain-english-example.md](plain-english-example.md)** — the same paragraph written twice, the default English an LLM writes and the plain English this section asks for, plus what changed between them. Read it once to calibrate the tone.

**Rewriting an existing doc for plainness** — the recipe is the `writing` skill's `references/rewriting-for-plainness.md`: commit the baseline first, split the doc between rewriters, then validate with fresh agents for fidelity, plainness and terminology.

## Concise — how much a doc says

**A doc is as short as its facts allow, and no shorter.** A reader finishes a runbook in one sitting and finds a fact in a spec without reading the spec; a fact in a doc nobody finishes is a fact nobody has. This section holds the full rule. A workspace that applies it to everything else it writes carries the one-line version in its own `CLAUDE.md`.

- **Every fact once.** State a fact in the doc that owns it, once, and link to it from everywhere else: never restated in another section, another doc, a summary or a gotcha list. A gotcha list holds the traps alone, one line each.
- **Fewer words, never fewer facts.** Cut rationale, narrative, hedges, repeated glosses and meta text (`as described above`, `the following`, `note that`). Keep every qualifier that changes the claim: `only`, `always`, `at the top level`, `on success`, a type, a default, a unit, a scope. A rewrite that shortens a doc runs the `writing` skill's `references/rewriting-for-plainness.md` recipe, whose fidelity pass is what finds a dropped qualifier.
- **The picture before the detail.** A doc for a reader new to the topic opens with the whole path in one code-fenced diagram or one short list, then the parts, then the steps, then the checks before shipping.
- **A table for things that share attributes.** Fields, filters, variables, contexts, commands, status codes, env variables: one row per thing, one column per attribute the reader looks up (`name | does | example`; `root | holds | present on`). Prose is for the one-off claim.
- **One example per idea, taken from a real file.** A config, a message, a command, as the system holds it and trimmed to the point. Never invented.
- **The runbook and the lookup are separate docs.** The steps a newcomer follows go in a how-to; what they look up while following them (every field, every filter, every variable root) goes in the spec the how-to links. That split is what keeps each one short.
- **A sentence carries one claim, and a bullet stays short, with a bold lead.** The layout rules below give the shape; this rule caps the length.
- **Size.** A how-to or a topic index fits on a few screens. A spec past about 200 lines splits by the question each part answers, per the one-purpose rule.

**A worked example sits in [plain-english-example.md](plain-english-example.md)**, beside the Plain English one: the same section written long and concise.

## How a doc is laid out

The shape rules. They apply to every doc under `docs/`.

- **Open with one line in the form `This page is a ...`** — what the doc is, in a sentence. Where the doc covers several things, that sentence is a colon then a list naming exactly what it covers, in the order it covers them.
- **Each section or scenario gets a one-line summary right after its heading** — what happens end to end. Skip it when the section is short and obvious. Write the summary as the sentence itself, never prefixed with a label: `Browse everything in a left-hand tree.`, not `One-line: browse everything in a left-hand tree.`
- **Bullets over paragraphs.** Bold the key noun phrase at the start of a bullet instead of writing a topic sentence.
- **One block per line.** Each paragraph, bullet and list item is a single unbroken line. Never hard-wrap prose to a column width — a mid-paragraph newline renders as a broken line break in Obsidian and other markdown viewers. Separate blocks with a blank line. Leave code fences, tables and YAML frontmatter exactly as they are.
- **Only characters you can type from a keyboard.** Write "section 9", not "§9".
- **Absolute dates**, never relative ones.
- **Name a team or a group, not an individual.**
- **A doc is mutable.** Edit the existing content in place so the doc always reads as the current truth. Never write "1" and then a separate "1 update" describing what changed, and never append a "changes" or "update" section unless asked. Log-shaped docs — sync logs, dated records — are append-only by nature and are the exception.
- **Anything written "for the team", and any file whose name starts with `ext`,** carries no reference to local documentation or code paths.

## Reference direction — the doc-group order

Links between docs point one way only, so no two docs ever depend on each other.

| Level | Groups | Trusts |
| --- | --- | --- |
| 1 (highest) | `business-specs/` · `references/` · `findings/` | upstream sources — vendor docs, standards, the code and the running system |
| 2 | `technical-specs/` | level 1 |
| 3 | `development/` | levels 1-2 |
| 4 (lowest) | `testing/` · `how-to/` · everything else (`artifacts/`, topic `README.md`, topic `glossary.md`) | levels 1-3 |

- **A lower level may link a higher one. A higher level may never link a lower one.** A `how-to` cites the spec it automates; the spec never cites the how-to. A `development` doc cites the design it builds; `technical-specs` never cites the plan.
- **Same level links freely** — one finding may cite another, a `how-to` may cite a `testing` doc.
- **Lower trusts higher, no re-deriving.** A level-3 or level-4 doc states the rule by linking the spec that owns it. It never restates it in its own words, never argues with it, never keeps a second copy that can drift. The topic's `glossary.md` is the one exception, and it copies a one-sentence gloss and nothing else. Disagree with a higher doc? Fix that doc, or open a register question — do not work around it downstream.
- **Level 1 trusts upstream, not us.** A `business-specs` doc is right because the product says so; a `references` doc because the vendor says so; a `findings` doc because it was reproduced. None of them justify themselves by pointing at one of our lower docs.
- **The fix when a link points the wrong way** is almost always that the content is in the wrong doc — move it up to the level that owns it, then link up from below.
- **Same rule for prose, not just links**: naming a lower doc without linking it is the same dependency.

## Topic layout

- **One folder per topic** — every child of `docs/` is a project, feature, subsystem or initiative, never a loose file.
- **Entry point**: a multi-doc topic has a `README.md` index in prose linking the docs it names; a single-doc topic is just that file. Add the topic to the tables in the workspace's `docs/README.md` under the right kind.
- **Topic-root files besides the index**: `glossary.md`, `open-questions.md`, `sync-log.md`, `known-issues.md`, `todo.md`. One each per topic, nowhere else in it. `todo.md` is the unplanned-work register — its own section below. `known-issues.md` holds the gaps a topic ships with — settled, deliberate, and each one named by what it costs and what closes it. A gap belongs there only once it is decided; anything undecided is an open question and lives in the register instead.
- **Start flat, grow into the folders above** only when a flat list gets hard to scan. Skip folders a topic does not need.

### Sub-topics

A sub-topic is a topic folder inside another topic. Example: a `<vendor>-mock/` folder inside the topic about the `<vendor>` integration, holding the docs about the mock of that vendor's API.

**Place a new topic before you create its folder.** Every new topic goes through these steps, including one the user names without saying where it goes:

1. Read the index tables in the workspace's `docs/README.md`, top-level topics and sub-topics both.
2. Test each top-level topic as the parent with the nesting rule below. A sub-topic is never a parent: a new topic that belongs to a sub-topic goes beside it, under the same top-level parent.
3. One topic passes: create the new topic inside it. None passes: create it at the top of `docs/`. Never create a parent topic only to hold the new one.
4. More than one passes, or the test cannot decide: ask the user, and offer each candidate parent and the top level as options.
5. Say in your reply where the topic went and which parent it passed, or that it went to the top level.

The same test runs when an existing topic grows a group of docs about one part of it — for example, the docs about one screen of an app, kept as prefixed files inside the app's topic. Once the part holds its own specs and runs, move it into a sub-topic.

- **Nest a topic only when it exists because of its parent** and would go if the parent went — a mock of the parent's external system, a tool built only for the parent's work. A topic that is only related stays a sibling at the top of `docs/`.
- **One level only.** A sub-topic never holds a sub-topic of its own.
- **Its folder never takes a reserved name**: a kind folder from the frontmatter table (`business-specs`, `technical-specs`, `references`, `development`, `findings`, `how-to`, `testing`, `artifacts`), a folder a workspace adds to that table, or a topic-root file name. Every other folder directly under a topic is a sub-topic.
- **A sub-topic is a full topic.** It has its own `README.md` with `type: Topic Index`, its own kind folders, and its own topic-root files. Every "one per topic" rule on this page counts it as a topic. A term the parent already defines links the parent's `glossary.md` and is never copied into the sub-topic's.
- **The parent `README.md` lists its sub-topics** in a `Sub-topics` table: the folder, and what it holds.
- **`docs/README.md` gives every sub-topic its own row**, directly under its parent's row. The index tables carry a `Parent` column after `Topic`: the Topic cell holds the sub-topic's own name, the Parent cell holds the parent topic's name, and the Parent cell stays empty for a top-level topic. The entry point links the sub-topic's `README.md` by its full path. A sub-topic named only inside its parent's description is a rule break: an agent scanning the index misses it.
- **Links between parent and sub-topic follow the doc-group order**, the same as links between any other topics. A sub-topic's `development/` doc may link the parent's `technical-specs/`; the parent's `technical-specs/` never links the sub-topic's `development/`.
- **Nesting a topic, or lifting one back out, is a move.** "When you move or add docs" below holds the steps. The sub-topic's own relative links to the rest of `docs/` gain or lose one `../`.

## The unplanned-work register — `todo.md`

One file per topic, at the topic root. It holds the work a topic has left open that **no planned work item carries**: no ticket, no story file, no line in a delivery plan. A reader opens it to find what would otherwise be lost.

- **A planned item's work never goes here.** Work a ticket or a story already covers belongs to that ticket or story, and adding it here gives it a second home that drifts from the first. A detail found while building a planned item goes into the item — or into the spec the item builds against — never into a second list. The test before writing a line: name the ticket or story that covers it. Found one, stop.
- **One tickable line each**, naming what to do, what it costs while the item is open, and what closes it.
- **A line may name a ticket only to act on that ticket** — close it, re-scope it, drop a link — never to track the work inside it.
- **An item leaves when its change lands.** Delete it; do not tick it and keep it.
- **It points at the owner of anything another file already holds** and restates none of it.

## The topic glossary — `glossary.md`

One file per topic, at the topic root. A reader who opened one doc without reading the rest of the topic looks a term up here.

- **One row per term this topic defines**: the term, the same one-sentence gloss its owning doc gives it, and a link to that doc.
- **Only what is ours.** A term is standard, and gets no row, if a reader can look it up in vendor or language documentation — Kafka, partition, Lambda, DynamoDB, HTTP, DLQ, idempotency. If the only place it is defined is our code, our config or this design, it is ours.
- **The owning doc keeps its inline gloss and its full definition.** The glossary carries the one sentence and nothing more.
- **A definition changes in the owning doc, then in the glossary row.** Same pass.

## Keeping findings fresh

A finding was true when written; code moves on. A stale one wastes the next agent's time.

- **Every finding gets a Validity check section** — the smallest copy-pasteable step showing whether it still holds: exact command, query, endpoint, `file:line` or grep, with the expected output for "still broken" vs "fixed". If it has a Reproduction section, point at that.
- **Write the Validity check against what the fix does not change.** Its reader has usually already applied the fix, so a check that inverts the moment somebody acts on the page is worse than none — it tells the one person who followed the advice that the finding is stale. A check against your own working copy is the common way to get this wrong: `ls <the file the fix creates>` fails before the fix and passes after, so it reports "fixed" to everyone including the people who never touched it. Ask the shared source of truth instead — what the repository tracks, what the remote holds, what the service answers — and say in the page that a local copy proves nothing once the fix is applied.
- **Run the Validity check before acting on a finding** — writing code, opening a PR, quoting it, telling the user. Treat a finding as a lead, not a fact, same as bot output.
- **Every finding carries a Status line** directly under its `# ` heading, `Status: Open` by default. A page with no Status line is a page nobody has checked.
- **Fixed or gone: delete the page.** A finding earns its place by describing something that can still happen. Once the fix is in, or the subject is gone, it is noise in the folder and noise in the index — it makes the next agent read a page to learn it does not apply. `git rm` it, drop its row from the topic index, and repair every inbound link before you finish. The git history keeps what happened, and the commit that fixed it is the real record.
- **Carry the lesson out before you delete the page.** Some fixed findings hold something the fix does not: how a tool actually behaves, a check that lies, a name that misleads. That belongs in the runbook or the technical spec it applies to, written as a plain statement — move it there first, then delete. Deleting is for the incident; the lesson survives it.
- **Repairing an inbound link means removing the dependency, not repointing it.** Fold the fact the sentence needed into the sentence, so the page that pointed at the finding stands on its own. A link left dangling is worse than the page you deleted.
- **Say what you deleted.** Name the pages in your reply, so the user can object to one.

## Links

- **External resources** (GitHub PRs and issues, vendor and standards docs): full URL in the body.
- **Other docs under `docs/`**: relative markdown link on the words naming the doc, never on a bare path — first mention in a section, not every mention.
- **Anything that leaves this machine** (PR descriptions and comments, GitHub issues): no `docs/` link, no local path. Self-contained.
- Moving or renaming a doc means fixing every inbound link — grep the topic for the old file name before you finish. The moved doc's own links and self-references break too, and "When you move or add docs" below holds those two passes.

## Open questions — interview first, then `open-questions.md`

An undecided thing is not documentation. Ask, and park only what nobody can answer yet.

- **Interview before writing it down.** A fork, a "TBD", an unsettled rule means asking the user — batched, each option stating its consequence. Their answer becomes a dated decision in the doc.
- **One register per topic** at the topic root, `open-questions.md`, and it is the only file in the workspace that holds open questions. It carries no Settled table and no history. One entry per question, holding these and nothing else:
  - **The question.** One sentence, answerable. What is undecided, not a description of the area it sits in.
  - **The proposed answer.** The reading the work runs on today. A proposal, never a fact, so it lives here and nowhere else.
  - **Opened.** The absolute date the question was raised.
  - **Affected once answered.** The docs and the code the answer changes, each named by path. This is the to-do list the answer triggers. A question with nothing named here is a question nobody needs answered.
- **Ids are stable** — never renumbered, never reused after a question leaves.
- **No doc carries an open question, a pointer to one, or any mention of one.** Every kind, no exception. Not the question, not the id, not a link to the register, not a working assumption, not a hedge. Where nothing is settled the doc stays silent. Only the topic index and `sync-log.md` may name the register at all, and this holds for answered questions too: write the answer as the flat rule, never `(settled question 4)`.
- **A development doc plans around the gap without naming it.** Write the working assumption as the plan's own decision (`phase 2 builds the retry effect with a fixed 3-attempt cap`) and put the question behind it in the register.
- **A spec states only what is fully clear.** Every sentence in a spec is a claim you verified. A rule you inferred, a behaviour you could not reproduce, a gap in the source: none of it goes in as prose. Say what you could not confirm in your reply instead.
- **Answering is one pass**: delete the entry, write the answer as a dated line in `development/decision-log.md`, then work down the `Affected once answered` list and make every change it names. The log is unnumbered, created by the first answer, and records the decision and its date — never the question, the options weighed or the argument.
- **Check before you finish**: grep the topic for `open-questions`, `TBD`, `to be confirmed`, `still open` and any question id pattern. A hit outside the register, the topic index or `sync-log.md` is a rule break.

## Upstream sync state — `sync-log.md`

A topic mirrored from an external source — a vendor's documentation, a standard, a tracker, an upstream repo — keeps the state of those sources in `sync-log.md` at the topic root.

- **What goes in it**: the source inventory (URLs, ids, versions), each source's last-modified date or release, a "Last synced" date at the top, what each re-read found, and any gotcha about reading that source.
- **No other doc carries sync state** — no source table, no version list, no "re-checked 2026-07-29" prose in a spec.
- **Append-only in spirit**: add the new entry; only the "Last synced" line and the timestamps get overwritten.
- **A sync is one pass**: append, update the header, then edit every spec the change affects.

## Sequential docs — the number prefix

- **Prefix files read in order** with their position: `1-setup.md`, `2-seed-data.md`, `3-run-the-flow.md`.
- **Only number a real sequence** — a number on independent docs is a false promise of order.
- **Inserting a step means renumbering** the rest, then fixing every inbound link.
- Combines with `draft-`, draft first: `draft-4-handover.md`.
- **A numbered set is read in order, so a term is defined once — in the earliest doc that needs it.** A later doc uses the bare term and links back to the doc that defined it on first use; it never repeats the definition, not in prose and not as a row in its own terms table.
- **The earliest doc owns the definition, so that is where it gets edited.** A definition that changes is changed there, once, and the later docs need no edit because they only ever named the term.
- **A later doc may narrow a term it did not define** when it means something tighter in its own context — say so in one clause on first use, name the owning doc, and do not restate the base definition.
- **One rule holds for every doc in the topic**: a doc that uses a term it did not define links the doc that owns it on first use, and carries no terms table of its own. A doc outside the numbered set links the topic's `glossary.md` when the owning doc is not obvious from where it sits.

## Draft docs — the `draft-` prefix

A `draft-` prefix marks a parked, unaccepted doc agents must not read for context, edit, or cite. The rule lives in the workspace `CLAUDE.md`; `.claude/settings.json` denies Read/Edit/Write on draft paths, so it is enforced.

- **Folders count too**: a folder named `draft` or `draft-<something>` parks its whole subtree at any depth, whatever the file names.
- **A draft is invisible to the rest of the docs** — no link, no row in any `README.md`, no mention in prose, not even an unlinked one.
- **Marking something draft is a removal too**: rename with the prefix, strip every reference to it or to anything inside it, same pass.
- **Promoting one** is the user dropping the prefix; the links and mentions come back then.

## When you move or add docs

- **A move breaks more than its inbound links, and a grep for the file name finds only those.** Inbound links, per the Links rule above. The moved doc's own relative links, which now resolve from the new folder: test every one and fix those that named a sibling of the old folder. And the sentences describing where the doc used to sit — `the tables above`, `this index`, `the section below` — each is now false, and a link checker cannot see them.
- **Adding a topic starts with its placement**: the steps under "Sub-topics" above decide whether it is a sub-topic, before its folder exists.
- Update the tables in the workspace's `docs/README.md` after adding a topic or changing its entry point.
