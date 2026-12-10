from services.orders.handler import get_order

ROUTES = {"get-order": lambda order_id: get_order(order_id)}


def call(command: str, *args):
    return ROUTES[command](*args)
