import unittest

from src.report import summarize, to_json


class ReportTest(unittest.TestCase):
    def test_summary_counts_orders_and_adds_amounts(self):
        orders = [{"amount_cents": 250}, {"amount_cents": 1000}]
        self.assertEqual(summarize(orders), {"count": 2, "total_cents": 1250})

    def test_json_keys_are_sorted(self):
        self.assertEqual(to_json({"b": 1, "a": 2}), '{"a": 2, "b": 1}')


if __name__ == "__main__":
    unittest.main()
