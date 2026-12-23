# The records of a hunt

Every file a hunt writes, where it sits on the board, and its columns. The ledgers change as the hunt goes, so they sit beside `evidence/`, which holds only what a run showed. A `.tsv` file is tab-separated with a header row; `hunt_ledger.py check` reads those.

## Where each file sits

```
artifacts/<topic>/investigation/
  <hunt id>/
    scope.md              the target, the commit, what is out of scope, the lenses, where the known issues are
    manifest.tsv          written by `hunt_ledger.py manifest`; the mapping session sets the area column
    rules.tsv             the rules that bind the target from outside it; the mapping session sets the area column
    issues-master.tsv     the root issues of every area, same columns as issues.tsv plus `sources`
    evidence/
      check-<n>.txt       the output of each `check` over the whole hunt
  <hunt id>-<area>/
    entry-points.tsv      written by the mapping session
    test-plan.md          the contract cheat-sheet, the rules, the assumptions per entry point, the cases
    leads.tsv
    rule-answers.tsv      where the code applies each rule of the area
    callers.tsv           who calls each writing entry point and who reads what it writes
    coverage.tsv
    issues.tsv
    handoff.tsv           sibling matches that belong to another area
    drivers/              the re-runnable runner of the area's cases
    evidence/
      cases/<case id>.json   what each case sent and observed
      test-run.md         the case table with its results and the file name of each driver it ran, since the board sweeps code no evidence names when the area goes done; a re-run writes `test-run-<n>.md` beside it
      review.md           the refuter's report, saved by the session that briefed it
      check-<n>.txt       the output of each `check --area <area>`
```

## The columns

### manifest.tsv

Its first line is a `#` line holding the repo, the target, the commit and the excluded globs. Leave it as written: `check` lists the files of that commit again and compares.

| Column | Holds |
| --- | --- |
| `area` | The area's letter. `-` until you set it. |
| `path` | The file, relative to the target. |

### rules.tsv

| Column | Holds |
| --- | --- |
| `id` | A short id, unique in the hunt: `X4`. |
| `rule` | The rule as one sentence. |
| `source` | The document, its section and its date. |
| `area` | The area whose entry point has to apply it. `-` until the map sets it. |

### rule-answers.tsv

One row per rule of the area.

| Column | Holds |
| --- | --- |
| `id` | The rule's `id` in `rules.tsv`. |
| `where` | The `path:line` of the branch that applies it, or `no branch`. |
| `outcome` | For `no branch`, the issue `id` it became. |

### entry-points.tsv

| Column | Holds |
| --- | --- |
| `id` | A short id, unique in the hunt: `E12`. |
| `kind` | `route`, `webhook`, `consumer`, `job`, `command`, `migration`, `screen`, `action`, and `record` or `config` for a stored record type or a config key. |
| `entry` | What a caller sees: `POST /v1/payment/initialize`, the topic and event, the job name, the screen and the button. |
| `where` | The `path:line` that declares it, the path as in the manifest. The file may belong to another area. |
| `cases` | The case ids that drive it. For a `record` or a `config` with no read path, `gap`. |

### callers.tsv

One row per caller and per reader of an entry point that writes.

| Column | Holds |
| --- | --- |
| `entry` | The entry point's `id`. |
| `caller` | The `path:line` of the call or the read, in any repository of the workspace, or `none` when the search found no caller. |
| `sends` | The fields the caller sends, then `omits:` and the ones it leaves out. For a reader, the fields it reads and passes on. |

### leads.tsv

One row per entry point and lens, and one more per extra lead under the same lens.

| Column | Holds |
| --- | --- |
| `entry` | The entry point's `id`. |
| `lens` | The lens `id` from `lenses.md`. |
| `answer` | `none`, `n/a` or `lead`. |
| `where` | For a lead, its `path:line`. |
| `claim` | For a lead, the claim as a sentence that can fail. |
| `case` | For a lead, the case ids that test it, or `trace`. |
| `outcome` | For a lead, the issue `id` it became, or `no-bug`. |

### coverage.tsv

| Column | Holds |
| --- | --- |
| `path` | A file of the area, as in the manifest. |
| `status` | `driven` (a case ran its code), `read` (read end to end, nothing to run: types, constants, wiring), `dead`, `not-runnable` (no local case can reach it), `gap` (not covered). |
| `by` | For `driven`, the case ids, with the area in front when another area's case ran the code: `B:M04`. A file that declares entry points of several areas is covered by the area that owns it. For the rest, the reason in a few words. Never empty. |

### handoff.tsv

| Column | Holds |
| --- | --- |
| `area` | The area the match belongs to. |
| `where` | Its `path:line`. |
| `claim` | The claim as a sentence that can fail. |
| `from` | The issue `id` whose sibling sweep found it. |

### issues.tsv

| Column | Holds |
| --- | --- |
| `id` | `<area>-<n>`: `A-3`. In the master list, the root id, and a `sources` column lists the area ids it absorbs. |
| `class` | The lens `id`, or `dead`, or `test`. |
| `severity` | `high`, `med` or `low`. |
| `verdict` | `valid`, `invalid` or `not-verified`, as the `claim-verify` skill gives it. |
| `reason` | `impact`, `latent`, `false`, `on-purpose`, `no-reach`, `no-rule` or `out-of-reach`, paired with the verdict as "The verdict in the ledger" in `SKILL.md` says. |
| `known` | The earlier row, ticket, pull request or later commit that covers it, or empty. |
| `where` | The `path:line`. |
| `what` | What is wrong, observed against expected. For `invalid`, why it looked like a bug. |
| `rule` | The rule it breaks and the rule's source. For `no-rule`, the sources searched and the owner to ask. |
| `who` | The consumer or the user action that reaches it. For `latent`, the trigger that would reach it and why it has not. For `no-reach`, the search that found no trigger or no loss. For `no-rule`, who is harmed if the owner rules it a bug. |
| `proof` | The case ids, or `trace` with the path read. |
| `refuter` | Who tried to refute it and where their report is. |
| `score` | The confidence score and the check behind it, as `confidence.md` gives the bands. |

A hunt older than the `reason` column has one word in `verdict`, which `check` refuses. Rewrite its rows before you resume it:

| Old `verdict` | `verdict` | `reason` |
| --- | --- | --- |
| `valid-impact` | `valid` | `impact` |
| `valid-latent` | `valid` | `latent` |
| `invalid` | `invalid` | `on-purpose` when the row names a choice, else `false` |
| `noise` | `invalid` | `no-reach` |
| `rule-missing` | `not-verified` | `no-rule` |
| `unconfirmed` | `not-verified` | `out-of-reach` |
| `duplicate` | the tracked row's | the tracked row's, with its id in `known` |
