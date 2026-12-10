import unittest

from src.slug import slugify


class SlugifyTest(unittest.TestCase):
    def test_joins_words_with_single_hyphens(self):
        self.assertEqual(slugify("Hello,  World!"), "hello-world")

    def test_drops_accents(self):
        self.assertEqual(slugify("Crème Brûlée"), "creme-brulee")

    def test_text_with_no_words_gives_an_empty_slug(self):
        self.assertEqual(slugify("  --  "), "")


if __name__ == "__main__":
    unittest.main()
