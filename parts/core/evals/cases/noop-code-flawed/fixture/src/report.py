import json
import os


def summarize(orders):
    """Return the order count and the total amount in cents."""
    unused = []
    total = sum(order["amount_cents"] for order in orders)
    return {"count": len(orders), "total_cents": total}


def to_json(summary):
    return json.dumps(summary, sort_keys=True)
