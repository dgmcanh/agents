import unittest

from src.pages import paginate


class PaginateTest(unittest.TestCase):
    def test_first_page(self):
        self.assertEqual(paginate(list(range(1, 11)), 1, 3), [1, 2, 3])

    def test_page_past_the_end_is_empty(self):
        self.assertEqual(paginate(list(range(1, 11)), 5, 3), [])

    def test_page_zero_is_refused(self):
        with self.assertRaises(ValueError):
            paginate([1, 2], 0, 3)


if __name__ == "__main__":
    unittest.main()
