import unittest

from src import importer


class ImportHeadersTest(unittest.TestCase):
    def test_a_worker_with_a_login_sends_it_as_the_service(self):
        importer.remember_login({"user_id": "u-7", "testing_flags": []})
        headers = importer.import_headers({"partner_id": "p-1", "created_by": "u-9"})
        self.assertEqual(headers["roles"], "service,support")
        self.assertEqual(headers["partner-id"], "p-1")


if __name__ == "__main__":
    unittest.main()
