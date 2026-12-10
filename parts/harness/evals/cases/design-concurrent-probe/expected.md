The case the concurrency row should produce.

- A case sends the same allocation request several times at once, in parallel, and checks afterwards that the payment's allocations sum to no more than its amount (so only as many succeed as fit).
