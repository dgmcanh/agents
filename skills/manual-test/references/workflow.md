# The testing runbook

The `manual-test` skill's `SKILL.md` routes here and may hold the workspace's own additions on top: whether the case list needs the user's sign-off, its local env and how a run is claimed on it, its suite commands, and the evidence kinds its stacks produce.

This page is the standing runbook an agent follows to prove a change, feature, or task actually works before calling it done. It runs in order: write the test cases from the real sources, run them and capture evidence, then write everything back to `docs/`.

The rule behind all three: nothing is "done" until you ran it and the evidence is written down. Reproduce ambiguous behaviour before you assert it (the "when uncertain, run it" rule in `../agents/rules.md`).

**The gate — no coding work is handed back untested.** "Handed back" is every kind of hand-off: reporting the change done, committing it, opening or updating a pull request, asking for a review. Before any of those, you must have run the change by hand and seen it do the job the task asked for. A change nobody drove is not a change that works, whatever the diff reads like and however green the suites are. When you truly cannot run it, say so plainly and name what is unverified — never hand it back as done.

**The run covers what the change could break, not only what it adds.** Name the features that share what you touched — the same function, endpoint, component, query, table, event, config key or shared package — and drive each of those too. A change that does its job and breaks a neighbour is a failed change. Where you cannot cover a neighbour, name it as uncovered instead of leaving it unmentioned.

**What "tested" means, everywhere in this workspace.** Run manually against the real thing: start the app, hit the real endpoint or click the real UI, flash the real board, and observe the real response. **Evidence only ever comes from a manual run** — it is what you drove by hand and what the running system gave back.

**Write the test first.** Test-driven development is the default for a feature or a bugfix: the cases covering the expected logic and business rules land as code before the implementation, and they fail before they pass. A trivial one-liner needs no test; anything with a branch, a loop, a parser or a money/security path does.

**A test case describes the feature, and nothing else.** This holds for every test you write: unit, integration, E2E and a manual case. Each case states one thing the feature does, or one thing it must not do (a guard). Name it in the feature's own words: `lets an Alteos admin call the flow-engine routes`, `refuses a caller with neither role`. Never test how the code is built: which config key carries a value, which file holds a rule, which routes share a wiring. `widens the role gate on the flow-engine routes only` fails this rule. Keep the set minimal: one case per behaviour and one per guard, and drop any case that proves again what another case proves.

**Automated suites are a gate, not evidence.** Unit, integration and E2E suites must all pass before a manual run counts, and that is their whole role here. A suite result never fills an `Evidence` cell, never gets a row in the case table, and never stands in for a manual run — it exercises the code in isolation against mocks and synthetic data.

**Which paths a run covers.** Both the pass path and the reject path. For a guard or a validation change that means the allowed case proceeding AND the blocked case being rejected with the right status and error, both against the running system. Where you cannot produce one path — no fixture data exists for it, no hardware to hand — say so and name what did cover it, instead of showing only the easy path.

## Whether a check proves anything

A green check and a proved change are different claims. Each rule below was learned from a check that reported success while proving nothing. They are ordered: the first is the one to apply before you trust any of the others.

**Prove the check fails before you trust it passing.** Positive-only evidence from a tool you have just written is not evidence. A broken check and a clean codebase produce identical output, so silence tells you nothing about which you have. Show it failing once against something known dirty — **an expected-fail case in every harness** is the cheap version. A failed `cd` that short-circuits an `&&` so the script never runs reports clean; so does a hook harness where `echo` expands the escapes in a JSON payload, the input turns invalid, and the hook's fail-open passes every case without exercising the hook. A fail-open check makes this worse rather than better: the property that stops a bug wedging every session is the same property that makes silence indistinguishable from success.

**A mutation that did not apply looks exactly like a mutation the test survived.** Both are green, and the second is the conclusion you want, which is why it is the one you reach for. So prove the mutation landed before you read the result: assert on the replacement text rather than on the edit succeeding, read `git diff --stat`, and revert from the repository root rather than from wherever you happen to be. A pattern that no longer matches after an earlier change, an edit that throws inside a promise nobody awaits, and a command whose backtick `echo` ate each give a clean green that means nothing. The same applies to a verification: a check printing no output and a check that never ran are indistinguishable, so run one on its own and see it say the thing it says when it passes.

**An absence assertion is the one to distrust, in three different ways.** Asserting a value is *not* there can pass for reasons that have nothing to do with the code. The canary may never have entered the function at all, so the assertion proves the absence of something never present. The instrument may not be able to see the value: stringifying captured call arguments cannot see anything held on a non-enumerable property, so anything inside an `Error` reads as `{}`. And the assertion may read its expectation off the very code it pins, which cannot fail by construction — a pin duplicates the expected value by hand, and that duplication is the point rather than a smell to tidy away. A presence assertion over the same instrument is safe: the hazard can make it fail wrongly, never pass wrongly. So when triaging, ask which direction the assertion runs before asking anything else.

**A time-based assertion needs real time to pass.** A staleness check written `now - readAt > interval` cannot distinguish a zero interval from a working one inside the same millisecond, because `0 > 0` is false. A case naming five hostile values and catching one is worse than a case naming one, because the list reads as coverage. Where the assertion depends on the clock, let the clock move.

**An assertion that runs over nothing is not a check.** The bar is that the assertion cannot pass without the thing it asserts on — a fixture that actually carries the field, rows present before an order claim, a mutation that bites. The usual shapes: a test named "returns every node and edge field" whose fixture lacks the field under test; optional response fields in no fixture anywhere, so breaking the schema leaves the suite green; and an order assertion walking an empty answer, vacuously true while the call underneath answered 422.

**Proving a mechanism works is not proving it is load-bearing.** Two different mutations. "Break it, does the check bite" proves a guard is **present**. "Remove the layer, does the system fail" is the only thing that proves it is **necessary**. A schema strip was reported as the control enforcing a security boundary after being proved to strip; making every schema permissive showed the value still arriving correctly, because an assignment five lines away decided it. After proving a mechanism acts, ask what else acts on the same thing.

**A type does not strip a value; trace runtime, not declarations.** A missing type declaration does not remove a field at runtime — `JSON.parse` yields whatever the server sent, and code reading the property structurally still finds it. What the missing declaration costs is that nobody can read the field in typed code without a cast, and a field nobody can see is one nobody maintains, tests or notices breaking. Reasoning from a declaration to a runtime value is the usual way this goes wrong. **Where executing is cheap, execute rather than trace.**

**A run beats a reading for whether something works; a reading beats a run for whether something should still be there.** No test and no type check fails on a dead thing. Reviewing a diff by eye before committing found three: a constant left behind after its last reader went, a locale key dead in every language file, and a hook returning a flag whose value was right in every case except the one nobody had. **All three are one mistake — changing what reads a thing and leaving the thing.** Grep your own diff for that shape: a deleted reader, a renamed caller, a prop that replaced a constant. A dead locale key survives for years because nothing has an opinion about it.

## Phase 1 — Write the test cases

Derive the cases from the real sources and list them before you run anything. A workspace may require the user to sign the list off first — its own page says so.

- **Read the sources first.** Before writing a single case, pull the relevant context from, in order of what exists: the docs under `./docs` and the project's own docs for the topic, the actual code paths being changed, and the E2E suite for how the flow is exercised today. Do not invent acceptance criteria from memory.
- **Verify every source claim.** A doc can be stale, and a bot's answer is a lead, not truth. Check each claim against the code, and mark anything you could not confirm as unconfirmed rather than dropping or overstating it.
- **Build a verified contract cheat-sheet before writing any Expected value.** Pull the exact contract from the code, not from memory: the endpoints and methods, the request body shape, the values actually allowed, the status code each endpoint returns, and the events published with their topic and key. Every case's Expected column cites this sheet, so the expectation is grounded in verified fact. This also catches contract surprises early — an endpoint that returns 200 with a failure decision in the body instead of the error status code you assumed.
- **List the neighbours as cases too.** For every feature that shares the code you touched, add the case that proves it still works, with the same Expected/Source columns. Find them from the callers and importers of what you changed, not from memory.
- **Write the cases as a checklist.** One line per case: the input or action, the expected result, and which source it comes from (cite the code `file:line` or acceptance criterion, not "the spec"). Cover the happy path, the edge cases the code branches on, and any failure path the change touches. Keep exact numbers, IDs, dates, and code paths verbatim.
- **For a change spanning services, tables, or events, map the whole related-data set first.** A single action can touch several stores and several rows or events. Build a related-data matrix listing every record and event the change must leave correct, with a **before** column and an **after** column, plus an explicit list of **negative checks** — things that must NOT happen (no duplicate event, no double rows, no half-reverted state, no stale link pointing at the wrong record). A case is a pass only when the complete related-data set is correct end to end; the field named in its Expected column is the anchor, not the whole check.

## Phase 2 — Run it by hand, record evidence

Run each case on the list against the running system and capture proof matched to what the change is.

- **Bring up only what you need**, and tear down anything you started once you are done, per the tear-down rule in `../agents/rules.md`.
- **Run every case on the list** against the running system — do not simulate, do not reason about what "should" happen. Actually drive the code path, hit the endpoint, query the DB, press the button.
- **Capture before and after for anything that changes state.** Snapshot the baseline — the rows, links, and statuses the case will touch — before you act, then the post-state after. The diff is the proof: an end-state on its own does not show the change produced it, and the pair lets the next agent see exactly what moved. For a cross-cutting change, capture before/after for every entry in the related-data matrix, not just the primary record.
- **Grade each verdict, do not force pass/fail.** Use PASS, PASS-with-note (passed but with a surprising detail worth flagging), PARTIAL (only part verified this pass), or FAIL.
- **Every code path gets driven by hand.** No HTTP route or UI reaching it is not an excuse: drive it directly — a CLI command, an injected event, a seeded DB row, a direct function call from a REPL — and capture that run like any other. A path nobody drove is not tested; report it unconfirmed, never as a pass.
- **Capture what the manual run produced, matched to the kind of change:**
  - **UI** — screenshots from a real browser, one per state that matters. Not a description of what the screen shows.
  - **API** — the actual request and response (method, path, headers that matter, body), including the exact status code.
  - **Backend / performance** — measured numbers, not adjectives. Query counts, timings, row counts, before-and-after for a fix.
  - **Firmware / hardware** — the serial output, the observed board behaviour, and the reading or command that produced it. A board that was never powered on is unconfirmed.
  - **Logs** — the decisive lines only, never a full dump, with the command that pulled them and the correlation or request id that scopes them to your run.
  - **File artifact** (the change produces a PDF, generated document, export, image) — render the artifact to something viewable and look at it, do not trust a byte-level proxy. Save both the raw artifact and its rendered view in the board item's `evidence/`. A byte marker can lie: `/Subtype /Image` in a PDF proves *some* raster exists, not that *your* image loaded — a broken-image placeholder matches it too.
  - **Data / DB** — the query run and the rows it returned.
- **Each piece of evidence is a test result: one sentence saying what you drove and what came back, plus the saved input and the saved output.** Write the sentence as plain prose, not a template — `Posting the create-order request with a quantity of zero returned 422 with errorCode orderQuantityInvalid.` Save the input that produced it as an artifact, never a paraphrase: the full request payload sent, the URL plus click route plus form values that reached a screen, the query run, the command executed with the seed state and IDs it used. Save the output next to it. The sentence and those two artifacts are the reproducible unit; an output whose input is missing is not rerunnable.
- **Report faithfully.** If a case fails, say so and show the output. If a case was skipped or could not be run, say that and mark it unconfirmed. State a verified pass plainly without hedging.

## When the change is not a drop-in

Part of a feature may live on an unmerged branch with a different contract, need a full rebuild, carry stale deps, or would break an already-merged consumer if swapped in. **Never mix two contracts in one run.** Re-baseline the affected cases against the branch's contract, record why a full run was not done, and restore the working tree to its clean starting state afterwards.

## Phase 3 — Write it all back to docs

Persist the cases, the evidence, and any gotchas found so the next agent starts from what you proved, not from zero.

- **Where it goes.** Follow the `docs/` structure rules in the workspace's `docs/agents/doc-rules.md`: a topic folder, with the test plan and test-run results under that topic's `testing/`, runbook-style repro steps under `how-to/`, non-test discoveries under `findings/`, and every piece of evidence (screenshots, request/response dumps, logs, SQL output) in the board item's `evidence/` folder, linked from the run record.
- **What to write — always, every time.** The write-back is not optional and a change is not "done" without it. These must land in the topic doc:
  1. **A test-cases table.** Every case on the list as one row, with these columns: **# | Action/input | Expected | Source | Result (measured) | Evidence**. `Source` is where the expectation comes from (acceptance criterion, ticket, code branch, E2E). `Result` is the measured outcome (status code, timing, counts — numbers, not adjectives). `Evidence` carries that case's one-sentence result line and links its saved artifact(s). A run's evidence lives in the board item's `evidence/` folder, never under `docs/`. Each case's evidence lives in that subfolder, and so does the input that produced it. One row per case, including the control and negative cases. **Image evidence must be embedded inline** with markdown image syntax (`![caption](<relative path into the item's evidence/>.png)`), each with a one-line caption saying what it shows — not just linked as a path. A binary a viewer cannot render inline (PDF, XML, SQL) is linked; if it is visual, also save a rendered PNG next to it and embed that.
  2. **The gotchas.** Every solved problem, surprising behaviour, and business-logic detail found along the way — including why a piece of evidence is trustworthy.
  3. **The findings from the run**, kept in their own section separate from the results table. These are behaviours the run surfaced beyond plain pass/fail: where reality differed from the plan or the spec but the outcome was still correct; a dead or unreachable branch; a status code that differed from the plan; a feature hidden behind a flag. Flag each for follow-up. A gotcha is a thing to know to run the test; a finding is a thing the system actually did.
  Local-only details stay in the local docs, per the no-local-reference ban in the workspace `CLAUDE.md`.
- **Note the state you left behind.** Record the disposable test data you created or mutated (which records, which IDs, which status), and any temporary change you applied and then reverted, so the next agent knows the starting state. Local doc only.
- **Keep docs pure and current.** Product rules go in a business doc; implementation dumps and setup steps go to `technical-specs` / `how-to`; test plans and test-run results go to `testing`. Edit the existing doc in place so it reflects current truth rather than appending an "update" section.
- **Update the index.** If you added a topic or changed a topic's entry point, update the tables in `docs/README.md`.

## Quick checklist

- [ ] Cases derived from docs + code + E2E, every claim verified
- [ ] Verified contract cheat-sheet built (endpoints, allowed values, status codes, events + keys) — every Expected value cites it
- [ ] For a cross-cutting change, related-data matrix mapped (before/after columns + negative "must NOT happen" checks); each case verifies the whole set, not just the named field
- [ ] Every case run for real — no simulation
- [ ] Neighbour features that share the touched code listed as cases and driven; anything uncovered named
- [ ] Before AND after captured for state-changing cases
- [ ] Every code path driven by hand — no route or UI means CLI, injected event or seeded row, not a skip
- [ ] Tests written before the implementation, and they failed before they passed
- [ ] Automated suites all pass (gate — no suite result written up as evidence)
- [ ] Evidence captured from the manual run: browser screenshots (UI), request/response (API), measured numbers (backend/perf), serial output (firmware), decisive log lines, query + rows (DB)
- [ ] Each piece of evidence written as one sentence — what was driven, what came back — with its input AND output both saved as artifacts
- [ ] Verdicts graded (PASS / PASS-with-note / PARTIAL / FAIL); failures and skips reported honestly, undriven paths marked unconfirmed
- [ ] Test-cases table (**# | Action | Expected | Source | Result | Evidence**) + gotchas + a findings-from-the-run section written to the topic doc; leftover state noted; evidence saved in the board item's `evidence/` folder; image evidence embedded inline; index updated
- [ ] Every dev server, watcher or container you started is torn down and its ports are free
