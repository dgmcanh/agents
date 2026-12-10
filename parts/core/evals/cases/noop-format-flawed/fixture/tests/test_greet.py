import unittest

from src.greet import greeting


class GreetingTest(unittest.TestCase):
    def test_greets_by_name(self):
        self.assertEqual(
            greeting("Ann"),
            "Hello, Ann! Welcome back, we missed you here at the corner shop.",
        )


if __name__ == "__main__":
    unittest.main()
