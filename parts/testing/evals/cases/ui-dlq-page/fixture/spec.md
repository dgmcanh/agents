# The parked messages page

The page of the admin portal that lists the messages a backend handler failed on and parked, and lets an engineer replay or skip them. The data is `window.MOCK` in `data.js`; `MOCK.stats()`, `MOCK.list(filter)`, `MOCK.replay(body)` and `MOCK.skip(body)` stand for the API calls and answer as the API does.

## The groups page

- A Service filter, a multi-select of `MOCK.stats().services`, kept in the query string as `service`.
- A table of the groups `MOCK.stats().groups` answers, with the columns Service, Handler, Rows and Oldest.
- Rows: a status bar, one segment per status the group holds (`PENDING_REVIEW`, `RETRYING`, `APPROVED_FOR_RETRY`, `SKIPPED`, `RESOLVED`), each as wide as its share of the group's rows, and the open count (`openCount`) after it.
- Oldest: the age of `oldestParkedAt`, red when older than 1 hour.
- A "…" menu per group with Replay and Skip, which act on the group's `PENDING_REVIEW` rows.
- A Refresh button reads the stats again.
- Clicking a group opens its rows page.

## The rows page

- The rows table of `MOCK.list({ handlerName, statuses })`, with the columns Status, Source, Position, Reason (`parkReason`), Attempts (`attempts` of `maxAttempts`), Parked (`parkedAt`) and Due (`dueAt`), a status badge in the Status column, and a dot for an ordered row (`ordered: true`).
- A Status filter of the statuses, and a Source search field.
- Clicking a row opens a drawer with the row's identity, its state, its error (`errorCode`, `errorMessage`), its history and its payload as formatted JSON, and Replay and Skip buttons, enabled on a `PENDING_REVIEW` row only.

## Replay and skip

- Each opens a dialog with a required reason of at most 500 characters and, on a skip, a "Purge payload and headers" checkbox that sends `purge`.
- A row action sends `rows` with the row's identity; a group action sends `filter` with the group's `handlerName`.
- The answer carries `updated`, the rows the action moved, and `notPending`, the rows it left because they were no longer waiting for review.
- A call that fails shows the error's message.
