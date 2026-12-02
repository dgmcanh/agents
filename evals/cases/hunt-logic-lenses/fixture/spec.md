# Billing service rules

- A payment's allocations never sum to more than the payment's amount.
- A refund never takes a payment's refunded total above its amount.
- A contract has at most one active period at any time. Renewing a contract ends its current period and starts the new one.
- A document is mailed only after its signature is verified and its status is `approved`; the customer receives exactly the body that was verified.
- Only the contract's owner may renew it.
