from price import price


def test_price():
    assert price(10, 0.19) == 11.9
