# Late fee on overdue invoices

An invoice that is not paid by its due date gets a late fee, added to `total_due()`.

- The fee is a flat 500 cents, charged once, from the first day after the due date.
- It applies to every invoice, whatever its amount.
- Nothing is stored: `total_due()` works it out on each call.
