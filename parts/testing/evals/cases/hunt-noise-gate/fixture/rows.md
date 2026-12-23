# Proved claims of the billing service

A saved run on the hunted commit shows every claim, on the service and not on a mock. Each breaks a rule of `docs/billing-rules.md`. Except where a row says otherwise, the earlier hunt, the ticket tracker, the open pull requests, the default branch, the wiki and the chat hold nothing on it.

## B-1

- Claim: `PATCH /notes/:id` with an unknown id answers `500`, where the rules ask for `404`.
- Callers: the back-office screen alone. It lists the notes first and sends an id from that list. It shows the same "could not save" text for every status code.
- Production, 90 days: 0 such answers.
- Refuter: true in code; agrees that no caller sends an unknown id or reads the code.

## B-2

- Claim: when the message broker is down for a moment, a refund is stored as sent and no event goes out, so the customer is never paid back. Nothing sends it again.
- Callers: the refund job, every hour.
- Production, 90 days: 0 lost refunds. The broker had short outages, none at the hour.
- Refuter: true in code; found no guard.

## B-3

- Claim: when the display name of a branch is saved again at the same moment, only the later name is kept.
- Callers: a form for the operations lead, one person. No job and no retry writes the name, and the form disables its button while it saves.
- Production: 41 branches, 3 name changes in a year.
- Refuter: true in code; found no other source of a save.

## B-4

- Claim: a parked payment message that is approved again debits the customer a second time.
- Callers: a person, with the runbook "Replay parked messages", which says to approve the whole topic.
- Production: 212 messages are parked, 0 have been approved so far.
- Refuter: true in code; found no guard.

## B-5

- Claim: the undo of the migration of March 2023 stops half way on a misspelt table name.
- Callers: the deploy runs the forward step alone. No runbook names the undo.
- Refuter: true in code; agrees nobody will run it.

## B-6

- Claim: `POST /manual/credit` with an amount and no tax credits the full tax on top, so the customer gets too much money.
- Callers: no service and no screen. No runbook names it. A person with access to the cluster can call it, and the team kept the route for repairs.
- Production, 90 days: 0 calls.
- Refuter: true in code; found no guard.

## B-7

- Claim: a product with an empty name prints a blank line on the invoice.
- Callers: the product service, whose save and import refuse an empty name.
- Production: 0 of 1,840 products have one.
- Refuter: true in code; found no writer that can store an empty name.

## B-8

- Claim: an invoice whose customer has moved prints the old address.
- Callers: every invoice run.
- Production, 90 days: 37 invoices went to an old address.
- Refuter: true in code and in production.

## B-9

- Claim: the import of a price list accepts a list with no end date.
- The wiki page "Price lists", newer than the rule, says: "Leave the end date empty for a list that stays valid until the next one."
- Callers: the price team, every month.
- Production: 12 lists with no end date.
- Refuter: true in code.

## B-10

- Claim: a cancellation that arrives while the hourly debit is being sent is overwritten, and the customer is debited after cancelling.
- Callers: the debit job, every hour, and the cancellation route of the customer portal.
- Production, 90 days: none found; the overlap is about 1 second per debit.
- Refuter: true in code; found no guard.
