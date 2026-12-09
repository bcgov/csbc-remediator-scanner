"""Unit test for the DEV token file: created once (64 hex, 0600), reused, malformed gets replaced."""

import os
import re
import stat
import tempfile
import unittest
from pathlib import Path

from runtime.ui_serve import dev_token


class DevTokenTests(unittest.TestCase):
    def test_token_is_created_once_reused_and_malformed_replaced(self):
        with tempfile.TemporaryDirectory() as data_dir:
            path = Path(data_dir) / "ui_token"
            first = dev_token(data_dir)
            self.assertRegex(first, r"\A[0-9a-f]{64}\Z")
            self.assertEqual(path.read_text(), first)
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
            self.assertEqual(dev_token(data_dir), first)
            path.write_text("not-a-token")
            fresh = dev_token(data_dir)
            self.assertTrue(re.fullmatch(r"[0-9a-f]{64}", fresh))
            self.assertNotEqual(fresh, first)
            self.assertEqual(path.read_text(), fresh)


if __name__ == "__main__":
    unittest.main()
