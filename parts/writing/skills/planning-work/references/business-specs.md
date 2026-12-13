# Maintain the business specs

`business-specs` holds the settled product rules as the product states them: the process, the states it passes through, what triggers each step, the wording and the windows a user sees. The test is that a rule stays true if the implementation were rewritten.

1. The sources are upstream, not the code: what the user tells you, the product notes, the issue tracker. Read them before you write.
2. Write the rule, never the mechanism. A table name, a topic, a service, a field path, a retry count belong in `technical-specs`.
3. **A rule the sources do not settle is not yours to invent.** Interview the user, and their answer becomes a dated decision in the doc. What nobody can answer yet follows the open-question law in SKILL.md.
4. Where the source is volatile — a board, a ticket, a page that moves — the state of that source belongs in the topic's `sync-log.md`, with nothing about it in the spec itself.
5. **A screen gets its task table here**, since what people come to do stays true through any rewrite. Its contents are the "The task table comes first" section of the `ui-check` skill's `references/usability.md`; read that section before you write the table. The checklist then carries at least one `Task:` line per screen, written as the task and its signal: `- [ ] F0. Task: from the alert link, an engineer replays every waiting message of one handler and sees them leave the waiting list.`
6. Your checklist reads these specs. Where a product rule and a plan disagree, fix the spec first, then the plan.
