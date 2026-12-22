import unittest

from src.notes.sync import resolve_conflict


class ResolveConflictTest(unittest.TestCase):
    def test_the_server_copy_is_kept(self):
        local = {"id": "a", "version": 1, "edited_at": 5, "text": "device"}
        remote = {"id": "a", "version": 2, "edited_at": 3, "text": "server"}
        self.assertEqual(resolve_conflict(local, remote)["text"], "server")


if __name__ == "__main__":
    unittest.main()
