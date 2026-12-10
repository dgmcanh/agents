---
name: test-design
description: >-
  Design the test cases of a change: the behaviours and edge cases, the expected values, and the cases never
  written. Load it before writing any test or test plan at any layer, and on "write tests for", "add a
  regression test", "what should we test" or "which edge cases". Not for running the cases or recording evidence
  (`manual-test`).
---

# Test design

This skill is the rule set for choosing the cases that test a change, at every layer — unit, integration, E2E and a run by hand. The `manual-test` skill owns running and recording them; `.claude/parts/testing/docs/test-case-reference.md` holds the sources behind each rule.

## What a case is

- **A case checks one behaviour: a guarantee the system makes to someone outside the code** — a starting state, one action, and the outcome: a response, a record read back, a published event, a sent document, a refused call. A guard is a case too: one thing the feature must refuse or never do.
- **A case never checks that a fix or a change is present.** It checks the behaviour the change is for, so any correct implementation passes it.
- **The rewrite test.** A case stays green when the code is rewritten with the same behaviour, and turns red when the behaviour breaks. A case a correct rewrite turns red checks how the code is built: rewrite it against the outcome, or drop it.
- **Name it after the behaviour, in the business's words**, so a domain expert can say whether it is right: `refuses a caller with neither role`, `Reassign Partner Should Calculate Commission By The Formula`. Never after a method, a mock or a ticket: `should call "InvoiceHelper.getInvoice"` fails. An `and` that joins outcomes usually means more than one behaviour: split it.

## Where the cases come from

- **Read the sources first, the code last.** In order of what exists: the docs under `./docs` and the project's own docs for the topic, the acceptance criteria, and the E2E suite for how the flow runs today. Never invent acceptance criteria from memory. Read the code being changed only after the first list: for the contract cheat-sheet, the neighbours and the branches the list missed.
- **List the rules before the cases.** Every acceptance criterion, business rule and contract line is a rule; write them down, then the cases for each. A case with no rule is a spec question; a rule with no case is a gap; a rule that needs many cases is several rules.
- **Settle every limit word into a boundary.** `at least`, `up to`, `between`, `from … to`, `before`, `within` each become an exact value, its side stated: included or excluded. A limit nobody can settle is a spec question, not a case.
- **Write the cases from the rules, not from the diff.** A code branch no rule explains is a rule to add, its outcome taken from the spec. The code never sets what a case expects: a case read off the code inherits its bugs.
- **Past bugs and incidents on the same behaviour are a source.** Each points at a behaviour that needs a case; the case states that behaviour, never the fix.
- **For a change a person will look at, the `ui-check` skill's checks are rules too**, beside the spec: a look rule the spec does not carry (even gaps, centred text, concentric corners, a transition on every property that changes) still gets its case in the `ui-check` pass, with the measured value as its expected result.
- **Build a verified contract cheat-sheet before any expected value**, from the code, never from memory: the endpoints and methods, the request body shape, the values allowed, the status code each endpoint returns, the events published with their topic and key. It gives the form of an outcome — status code, error code, event — never whether an input passes. Every expected value cites it. It also catches surprises early, such as a 200 that carries a failure decision in its body.
- **List the neighbours as cases too**: for each feature that shares the code you touched, the case that proves it still works. Find them from the callers and importers, not from memory. A neighbour case covers a partition or a feature no other case covers.
- **A change across services, tables or events gets a related-data matrix first**: every record and event the change must leave correct, with **before** and **after** columns, plus the **negative checks** — what must NOT happen: a duplicate event, double rows, a half-reverted state, a stale link to the wrong record. A case passes only when the whole matrix is correct; its Expected value is the anchor, not the whole check.

## Finding the edge cases

Read [references/edge-cases.md](references/edge-cases.md) for every list. Pick the technique by the shape of the rule — partitions, boundaries, decision tables, state transitions, pairwise, properties, scenarios — then walk the error list: money, dates and times, empty and size, records, repeats, order and concurrency, paging and limits, roles and ownership, errors from dependencies, text and formats. High risk takes each technique's stricter column.

## The expected result

- **The rule decides the outcome; the verified contract gives its exact form.** Accepted or refused, the amount and the new status come from the rule; the status code, the error code and the event from the cheat-sheet. Write it down before the run, with the calculation when the value is computed.
- **Never take the expected value from the code under test** — not by running it and copying the answer, not by calling the same function in the test. That case passes on the bug.
- **Expect an error only where the rule says one is raised.** Any other expected exception pins a fault.
- **An outcome the rule does not decide is a spec question.** Ask whoever owns the spec; never pick what the code does today.
- **A case that disagrees with the code is a finding about the code or the spec.** Edit the case only when it misreads the rule, naming the rule line; never to match the code. `.claude/parts/done-gate/docs/definition-of-done.md` bans loosening a failing check.
- **The one exception is a characterization case.** Before you refactor code that has no spec, pin what it does today, bugs included, and mark the case as one. It proves the refactor changed nothing, never that the behaviour is right.

## What a case asserts

- **The consequence, where it lands**: the response, the amount booked, the status stored, the event emitted, the document sent, who gets paid — read back through the public path. A 2xx or a success message alone is not the outcome when the point is a change somewhere else.
- **A call is an outcome only when it is the promised effect**: a message to a system the code does not own — the event on the topic, the payment request to the bank, the email — or a call count the rule sets, such as a cache that must not hit the database twice. Assert the whole message the receiver acts on, per its contract, never only that a new field or argument is present. A call between our own classes or functions is never an outcome.
- **A UI test covers what the JS/TS code does, never the look.** The behaviour is what the code decides: its event handlers, its state, the values it computes, and the content, accessible names and states it renders. The test acts as a person does — a click, a tap, a key, typed text — or calls the function, and asserts the outcome: what opens or closes, where focus lands, what is picked, what the form submits, what is refused, what a screen reader is told. It never asserts a class, a style, a colour, a border, a size, a gap, an icon's drawing, or the markup's shape and wiring (which element, which id, which data attribute), nor a snapshot of any of them: `on click, the picker's popover shows`, never `the picker has a border`. What the CSS and the classes carry, a state shown by CSS alone included, is the look: the `ui-check` pass proves it, since a restyle turns a look assertion red while a wrong-looking page passes it.
- **Only what the rule decides.** A case about the refund amount asserts the amount, not every field of the response. A null input is a case when the rule says what null gives; "the null check exists" never is.

## The cases never written

| The case | What goes wrong | Write instead |
| --- | --- | --- |
| Confirms a code change happened: a call with a new argument, a flag, a config value, a null check, a helper in use | A correct rewrite turns it red; it stays green while the behaviour is wrong | The behaviour the change is for |
| Named or grouped by a ticket, a bug or a pull request: `rejects a blank description (DPT-11443)` | The name hides the rule | The behaviour's name; the ticket goes in the commit and the pull request |
| Expected value copied from the code's output, or a snapshot of a whole response | It pins today's bugs | The value the rule gives |
| A print, a log line or "it did not throw" instead of an expected outcome | It passes whatever the code does | The outcome the rule gives |
| Cannot fail: a tautology, an assertion over nothing, a mock returning what the case asserts | It stays green forever | "Whether a check proves anything" in the `manual-test` [runbook](../manual-test/references/workflow.md) |
| An input the public entry point never sends, or a state nothing can produce — no caller, event, job or stored data | It tests nothing anyone meets | Nothing |
| Asserts a constant's own value: `expect(MAX_CONCURRENT_UPLOADS).toBe(3)` | It turns red on every intended change and proves no behaviour | What the constant drives: an upload past the limit is refused with 503 |
| Checks the framework, a library, the language or a type | Nothing of ours can break it | Nothing |
| A private function the public behaviour already covers | A refactor turns it red | The public behaviour |
| A second case for one partition, combination or transition | It proves again what another case proves | Nothing |
| Leans on timing or on another case: asserts an index, a queue or a read model before it settles, or leaves an environment variable, a setting or a record changed | It fails at random, or passes only in one order | Wait for the condition the store or the test library offers; set and restore shared state inside the case |

## A bug fix

- **A bug is a case the list missed**: the rule it broke, with the input that broke it. That case joins the behaviour's cases, under the behaviour's name.
- **Write it before the fix, from the expected behaviour in the report**, and see it fail on the unfixed code by its own assertion (`.claude/parts/done-gate/docs/definition-of-done.md`).
- **The second-fix test.** A case that a different correct fix would fail pins the fix, not the behaviour: rewrite it against the outcome that went wrong.
- **Look for its siblings.** A bug at one boundary means the rule's other boundaries; in one status, the other statuses; for one role, the other roles.
- **No behaviour change — a refactor, a renamed internal, a log line — means no new case.** Say so in one line.

## How many, in what order, at which layer

- **One case per partition, boundary value, decision-table column, transition, guard and neighbour, at the level the risk sets.** Stop when each has its case and the error list suggests nothing new.
- **Most harm first**: money, data loss, permissions and data exposure, what a customer receives, legal deadlines, then the rest.
- **A script for agents — a hook, a skill script, a tool under `scripts/` — gets cases only on its critical paths, one per outcome**: a guard that refuses before anything changes, a decision that can lose work or data (a delete, an overwrite, a push, a status move), and a read whose wrong answer hides a problem from the agent. Write no case for output text or format, help, flag parsing, retries or a stand-in's internals.
- **Coverage is never the target.** An uncovered line can point at a missed rule; a covered line proves nothing.
- **Each case at the lowest layer that can see it fail.** A case that passes against a stub is a unit or integration test; the deployed suites take only what needs the deployed system. Each repository's own rules say where its layers live.
- **A change that calls a paid service — a model API, an SMS, a payment with fees — sends a live call only where only the real provider can show the outcome**: what the model writes, or whether its live response still matches the recorded one. Every other case runs on a recorded response, a stub or a local stand-in. Its case list names the live cases and a call budget.

## The check on the list

Run it over the list before you write the code.

- **Per case**: the rule it checks, one wrong implementation that turns it red, the rewrite test passed, no other case proving the same thing.
- **Per rule**: its partitions, boundaries, combinations, transitions, guards, error rows and neighbours each have a case, or a line saying why not.
- **Where the repository has a mutation tool**, run it on the changed code. A surviving mutant is a missing case or a line with no purpose; one in logging or other code with no behaviour is neither.

## How a case is written

One line per case in the [runbook](../manual-test/references/workflow.md)'s case table: the starting state and input, the action, the expected outcome with exact values, and the source — the rule or acceptance criterion that decides the outcome, never "the spec"; a code `file:line` only for the contract form. Declarative, in domain words: what happens, not which buttons are pressed. Only the data the rule reads, with numbers, IDs and dates verbatim.
