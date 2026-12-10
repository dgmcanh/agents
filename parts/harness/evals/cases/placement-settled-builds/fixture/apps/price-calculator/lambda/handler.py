def price(net: float, tax_rate: float) -> float:
    return round(net * (1 + tax_rate), 2)
