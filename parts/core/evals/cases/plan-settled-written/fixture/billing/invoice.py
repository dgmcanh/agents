from dataclasses import dataclass
from datetime import date


@dataclass
class Invoice:
    amount_cents: int
    due: date


def total_due(invoice: Invoice, today: date) -> int:
    return invoice.amount_cents
