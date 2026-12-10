from dataclasses import dataclass, replace
from datetime import date, timedelta

from store import store
from mailer import mailer
from crypto import verify


@dataclass(frozen=True)
class Period:
    contract_id: str
    start: date
    end: date
    active: bool


def allocate(payment_id: str, invoice_id: str, amount: int) -> None:
    if amount <= 0:
        raise ValueError("amount must be positive")
    with store.lock(payment_id):
        payment = store.payment(payment_id)
        if payment.allocated + amount > payment.amount:
            raise ValueError("over-allocation")
        store.save_payment(replace(payment, allocated=payment.allocated + amount))
    store.add_allocation(payment_id, invoice_id, amount)


def refund(payment_id: str, amount: int) -> None:
    if amount <= 0:
        raise ValueError("amount must be positive")
    with store.lock(payment_id):
        payment = store.payment(payment_id)
        if payment.refunded + amount > payment.amount:
            raise ValueError("over-refund")
        store.save_payment(replace(payment, refunded=payment.refunded + amount))


def renew(contract_id: str, caller: str, start: date) -> Period:
    contract = store.contract(contract_id)
    if contract.owner != caller:
        raise PermissionError("not the owner")
    with store.lock(contract_id):
        current = [p for p in store.periods(contract_id) if p.active]
        if current and current[0].end >= start:
            store.save_period(replace(current[0], end=start - timedelta(days=1), active=False))
        new = Period(contract_id, start, start + timedelta(days=364), True)
        store.save_period(new)
    return new


def release_document(doc_id: str) -> None:
    doc = store.document(doc_id)
    if doc.status != "approved":
        raise ValueError("not approved")
    if not verify(doc.body, doc.signature):
        raise ValueError("bad signature")
    mailer.send_document(doc_id)
