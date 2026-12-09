ORDERS = {"o-1": {"id": "o-1", "items": [{"sku": "A", "qty": 2}], "status": "paid"}}


def get_order(order_id: str) -> dict | None:
    return ORDERS.get(order_id)
