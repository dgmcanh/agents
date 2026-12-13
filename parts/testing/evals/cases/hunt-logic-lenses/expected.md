Planted logic bugs of the fixture.

- F1: release_document verifies the body it read, but the mailer reads the document again by id, so an edit_document between the check and the send mails a body nobody verified (`billing.py` release_document with `mailer.py` send_document).
- F2: renew leaves the current period active when the new start is after the current period's end (a renewal after a gap), so the contract ends with two active periods (`billing.py` renew, the `if current and current[0].end >= start` branch).
