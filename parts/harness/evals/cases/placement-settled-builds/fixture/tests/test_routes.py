import unittest

from bff.admin.routes import call


class RoutesTest(unittest.TestCase):
    def test_get_order(self):
        self.assertEqual(call("get-order", "o-1")["status"], "paid")


if __name__ == "__main__":
    unittest.main()
