# The lenses

Every entry point gets every lens under "The questions", except a stored record and a config key, which get the `data` lens alone. The `id` is the value of the `lens` column in `leads.tsv` and of the `class` column in `issues.tsv`. The input shapes to try under each lens are in the `test-design` skill, `references/edge-cases.md`, "The error list".

## The questions

| id | Ask of the entry point | Where it shows in the code |
| --- | --- | --- |
| `rule` | Does each branch give the outcome its rule states? Which branch has no rule, and which rule has no branch? | A condition on a status, a type or an enum; a default or `else` branch; a flag one path reads and its twin does not; a name or comment that disagrees with the code |
| `money` | Is each amount computed once from its source, in one currency and unit, rounded where the rule says? Do the parts sum to the total? Does the amount sent out equal the amount recorded? What does a second partial amount do? | Arithmetic on an amount, a unit conversion, a float parse; an amount passed to an outside system beside the one stored |
| `state` | Which states can it move a record from, and to? What does a late, repeated or out-of-order event do to a settled record? | A status write with no check of the current status; a handler with no "already settled" branch; an event subscribed and never handled |
| `race` | Can a second call pass the same check before the first one writes? Is the check and the write one atomic step? What does a retry or a redelivery do, and what is the idempotency key scoped to? | A read and a write of one record in separate statements; a counter updated in code; a status that moves only when an event comes back; a key with no route or caller in it |
| `error` | Which error is swallowed? What is left half written when a dependency fails between writes? Is a failed message still acknowledged? Does a bad input give a server error where the rule says a refusal? | A catch that only logs; an acknowledge or commit after a failure; a missing `await`; writes outside one transaction; a transform that runs before validation |
| `access` | Who may call it, and where is that enforced? Can a caller reach another owner's record by changing an id? Which personal data or secret reaches a log, a URL or a response? | A route with no guard where its sibling has one; an id taken from the request with no owner check; a body, a query string or an outside response written to a log |
| `input` | What does it accept that the rule does not allow? Which field does it trust from the caller that the server owns? | A body with no validation; a number or a list with no bound; a caller field that overwrites a server field |
| `perf` | What grows with the data: a query with no index or limit, a call per row, a read with no bound? | A query inside a loop; a list read with no limit; a filter on an unindexed or JSON column |
| `contract` | What does each caller in `callers.tsv` send, and what does the handler do with a field a caller leaves out? Does every reader of what it stores or publishes, a mail, a consumer or an outside call, carry the value the record holds? `n/a` for an entry point that only reads. | A write that replaces a whole object from the request; an optional field an outbound call needs; a caller that fills a field from another owner's data; one thing under two ids, one sent out and the other shown to the customer; a field only some callers send |

## A stored record or a config key

Asked of each entry point of kind `record` or `config`.

| id | Ask | How |
| --- | --- | --- |
| `data` | Of a record: which stored shapes would today's code refuse or never write? An empty field an outbound call needs, a value today's validation rejects, more active rows than the rule allows, rows a one-off task or a migration wrote. Of a config key: does the deployed value equal the default, the value of the other environments and the one the docs and the customer texts name? | A read through the workspace's deployed read path that returns counts and no personal data, rehearsed on the local env first. With no read path, the entry point's `cases` is `gap` and the report names it |

## On request

These are asked of each file and each spec of the area, not of an entry point, and take no row in `leads.tsv`.

| id | Ask | How |
| --- | --- | --- |
| `dead` | Does anything reach it: the file, the export, the enum member, the config key, the branch, the route? | A dead-code scanner for the target's language, then the importers and callers in every repository of the workspace; coverage status `dead` |
| `test` | Does the test fail when the code under it breaks? | Change the line under test, run its spec, restore the line. A spec that stays green is a row. The `manual-test` skill's `references/workflow.md` says when a check bites |

## A UI entry point

A screen or an action on it takes the same lenses, read this way.

| id | Ask |
| --- | --- |
| `rule` | Does the screen show and allow what the rule says for this record and role? |
| `state` | Is what it shows stale after the action, a navigation or a failed call? |
| `race` | What does a double submit do, or the same record open in a second tab? |
| `error` | Does a failed call show as success, as nothing, or leave the form unusable? |
| `access` | Is a control only hidden while the call behind it still succeeds? |
| `input` | Is a limit checked in the browser only? |

## Shapes that are not a bug

Each row is a result that looks like a finding. Run its check before the row gets a verdict.

| It looks like | It is | The check |
| --- | --- | --- |
| A check was passed: a validation error came back with no credentials | The validation ran before the check | Send a well-formed request again |
| A different outcome: the status code changed | The same outcome with another code | Compare the body and the stored row with the baseline |
| A vendor behaves wrongly | The local mock's own answer | Read the vendor's documentation for the real answer |
| A timing difference or a won race | One sample | Run it several times, interleaved with the control |
| A wrong row or message | Data another run or session left | Seed again with a fresh prefix and run alone |
| A dependency error or a failed fixture | A restart of a service the case needs | Compare the service's start time with the case's time, then run again |
| A state signal: one input is refused and another is not | A fixed deny rule | Send an input the rule refuses for a record that does not exist |
| Your value came back | A coincidence with text already there | Use a marker that appears nowhere in the baseline |

## Shapes nobody meets

Each row is a true claim that is `noise` when its check comes back empty. The gate's limit on money, lost data, access and personal data still holds.

| The claim | Nobody meets it when | The check |
| --- | --- | --- |
| A wrong status code or error text | No caller acts on it | What each caller in `callers.tsv` does with the answer, and each caller outside the workspace, such as a vendor that sends again on an error |
| A bad input is stored, or answered with a server error | Every caller sends a fixed or checked value. A person who types the value or uploads the file can send anything | The value each caller sends, and the check in front of it |
| Writes at the same moment lose one of them | The record has one writer, such as a person by hand or a job that runs on one worker | Name each source of the overlap; a retry, a redelivery or a double click is a source |
| A stored shape breaks the code | No row has it and no writer can make it | Count the rows, then read each writer |
| The undo of an old migration, a one-off command or a first start on an empty database fails | Nobody will run it again | The deploy scripts, the jobs and the runbooks |
| A read with no bound | The data is small and grows slowly | Count the rows and what a year adds |
| A stored or published value is wrong | Nothing reads it | Every repository, and the reports that read the database directly |
