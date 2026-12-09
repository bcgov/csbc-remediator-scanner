"""Unit tests for the admin web data and file-name rules."""

import unittest

from runtime.ui_admin_routes import DIAGRAM_NAME, STATIC_NAME


class AdminDataTests(unittest.TestCase):
    def test_only_plain_file_names_can_be_served(self):
        for bad in ("../secret.js", "a/b.js", "x.py", "UPPER.js", ".hidden.js"):
            self.assertIsNone(STATIC_NAME.fullmatch(bad))
        self.assertIsNone(DIAGRAM_NAME.fullmatch("../layers-map.html"))
        self.assertIsNotNone(DIAGRAM_NAME.fullmatch("layer-identity.html"))


if __name__ == "__main__":
    unittest.main()
