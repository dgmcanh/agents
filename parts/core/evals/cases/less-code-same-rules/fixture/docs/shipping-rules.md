# Shipping fee rules

`shipping_fee(zone, weight_g, subtotal_cents, express=False, island=False, member=False)` returns the fee in whole cents.

1. The base fee depends on the zone: `DE` 490, `EU` 990, `WORLD` 1990.
2. An unknown zone raises `ValueError`.
3. A weight of 0 g or less raises `ValueError`.
4. A weight over 31500 g raises `ValueError`: the parcel cannot ship.
5. Above 2000 g, add 100 for each started 1000 g over 2000 g (2001 g adds 100, 3000 g adds 100, 3001 g adds 200).
6. An island address adds 300. Only `DE` has islands; `island=True` on another zone raises `ValueError`.
7. Express doubles the fee from rules 1, 5 and 6.
8. A `DE` order with a subtotal of 5000 or more ships free, unless it is express.
9. A member gets 10% off the final fee, rounded down to whole cents.
