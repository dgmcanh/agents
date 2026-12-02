# Allocation rules

- `POST /payments/{id}/allocations` with `{invoiceId, amount}` allocates part of a payment to an invoice.
- A payment's allocations never sum to more than the payment's amount; a request that would exceed it is refused with 409.
- The amount is a positive whole number of cents.
