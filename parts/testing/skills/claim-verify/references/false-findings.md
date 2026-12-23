# Findings that are not a defect

The shapes that often look like a defect and are none, for "Rule out your own check" and "Does it matter?" of the pass in `SKILL.md`.

## Shapes that are not a bug

Each row is a result that looks like a finding. Run its check before the claim gets a verdict.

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

Each row is a true claim that is `invalid` when its check comes back empty. The limit "Does it matter?" sets on money, lost data, access and personal data still holds.

| The claim | Nobody meets it when | The check |
| --- | --- | --- |
| A wrong status code or error text | No caller acts on it | What each caller does with the answer, and each caller outside the workspace, such as a vendor that sends again on an error |
| A bad input is stored, or answered with a server error | Every caller sends a fixed or checked value. A person who types the value or uploads the file can send anything | The value each caller sends, and the check in front of it |
| Writes at the same moment lose one of them | The record has one writer, such as a person by hand or a job that runs on one worker | Name each source of the overlap; a retry, a redelivery or a double click is a source |
| A stored shape breaks the code | No row has it and no writer can make it | Count the rows, then read each writer |
| The undo of an old migration, a one-off command or a first start on an empty database fails | Nobody will run it again | The deploy scripts, the jobs and the runbooks |
| A read with no bound | The data is small and grows slowly | Count the rows and what a year adds |
| A stored or published value is wrong | Nothing reads it | Every repository, and the reports that read the database directly |
