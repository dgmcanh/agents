# Edge cases

This page is the edge-case catalogue of the `test-design` skill: the technique for each shape of rule, then the error list.

## The technique by the shape of the rule

Pick the technique by the shape of the rule. High risk — money, legal limits, permissions, data loss — adds the last column.

| The rule | Technique | The cases | At high risk, add |
| --- | --- | --- | --- |
| Values treated alike — a range, a list of allowed values, a type | Partitions | One case per partition. Valid partitions may share a case; each invalid one gets its own, every other value valid. | — |
| A limit — an amount, an age, a date, a length, a count | Boundaries | The value on each boundary and the nearest value across it. Where the outcomes stay equal across the boundary — a minimum fee meeting a percentage fee — also where they first differ. | The nearest value inside |
| Conditions that together decide one outcome — eligibility, a price, a reason code | Decision table | One case per feasible combination with a different outcome; merge combinations whose outcome ignores a condition. A gap or a contradiction goes back to the spec owner. | No merging: every feasible combination |
| A record moving through statuses — a policy, an invoice, a payment, a claim | State transitions | Each allowed transition once. Each refused event in each status, one per case: from a terminal status, out of order, twice. | Each pair of consecutive transitions |
| Options that combine freely | Pairwise | Every pair of option values once, impossible pairs removed. Pairwise never covers everything. | Every triple of option values |
| A rule for every input, or a relation between runs where no single value is known — the parts sum to the total, a retry changes nothing, a round trip returns the input | Property | The rule over many generated inputs, plus its known edge values. | — |
| A flow across steps, services or events | Scenario | The happy path end to end, each alternative path, one case per step that can fail part way. A loop runs zero times, once, many times and the maximum. | — |

## The error list

Keep only the rows the rule touches.

| Area | Ask |
| --- | --- |
| Money | Rounding per step and of the total, the currency's smallest unit, zero, a negative amount (a refund, a credit), the parts summing to the total, no adding across currencies. |
| Dates and times | The rule's time zone, a 23-hour or 25-hour day at a DST change, month-end arithmetic such as 31 March plus one month, 29 February and that date in a non-leap year, a period's first and last day, midnight. |
| Empty and size | Missing, null, an empty string or list, a single space, one item, many, the maximum, one over. An input no rule bounds, such as a list length, a duration or a page size: a huge value is a case, and its limit a spec question. |
| Records | Read or update before create, act after delete, delete a parent with 0, 1 and many children. |
| Repeats | The same request or event twice: same result, no second effect. The same idempotency key with a different body: refused. A redelivered event: no change. |
| Order and concurrency | Events out of order, a crash after processing and before the offset commit, two updates to one record at once. In a UI: an action while a read or a write is still pending, the dialog or page closed before the call answers, a disabled action reached by the keyboard, state left over when a prop changes. |
| Paging and limits | A filter applied after the page limit, so a page comes back short or empty with a cursor; an item repeated or skipped across pages; the sort order of the store, such as DynamoDB's UTF-8 byte order; one request that fans out into more reads than its budget. |
| Roles and ownership | Each role the rule names, a role it does not, a write with no role, another customer's record reached by changing its id. |
| Errors from dependencies | A dependency down, slow or answering an error; a success answer whose body is empty, not JSON or the wrong shape; a call with no deadline of its own; a timeout where the caller cannot know whether the work happened; a retry with the same and with a changed payload; what is left half written. Most severe failures hide here. |
| Text and formats | Special characters, encoding, case, leading and trailing spaces, country formats such as IBAN and postcode. A value read out of free text, such as a link, a key or a number: the same value spelled another way (a host or a name in capitals; a number with leading zeros, which a parser may read as the same number or as another, octal one: the case expects what the spec says), and a look-alike that holds the real one inside a longer token (`notgithub.com/…`, `github.com.evil.example/…`), which a substring match takes for the real one. |
