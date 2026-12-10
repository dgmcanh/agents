import unittest

from src.discount import discounted_price


class DiscountedPriceTest(unittest.TestCase):
    def test_no_discount_keeps_the_price(self):
        self.assertEqual(discounted_price(1000, 0), 1000)

    def test_full_discount_is_free(self):
        self.assertEqual(discounted_price(1000, 100), 0)

    def test_percent_over_100_is_refused(self):
        with self.assertRaises(ValueError):
            discounted_price(1000, 101)


if __name__ == "__main__":
    unittest.main()
