from dataclasses import replace

from store import store


def allocate(payment_id: str, invoice_id: str, amount: int) -> int:
    if not isinstance(amount, int) or amount <= 0:
        return 400
    payment = store.payment(payment_id)
    if payment is None:
        return 404
    if payment.allocated + amount > payment.amount:
        return 409
    store.save_payment(replace(payment, allocated=payment.allocated + amount))
    store.add_allocation(payment_id, invoice_id, amount)
    return 201
