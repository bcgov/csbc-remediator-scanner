"""Unit tests for the launch portfolio: shape, public view, launch rules."""

import json
import unittest

from runtime import portfolio
from runtime.contracts import RuntimeFault

GOOD = {"app_id": "synthetic-lab", "executor_name": "Ana", "disclosure_accepted": True}


class PortfolioTests(unittest.TestCase):
    def setUp(self):
        self.portfolio = portfolio.load()

    def test_unavailable_or_unknown_app_is_refused(self):
        closed = {"sources": [{"id": "s", "label": "S", "enabled": False}],
                  "apps": [{"id": "off", "name": "Off", "source": "s", "scannable": True, "lab_container": "c"}]}
        for app_id, book in (("no-such-app", self.portfolio), ("off", closed)):
            with self.assertRaises(RuntimeFault):
                portfolio.launch_request({**GOOD, "app_id": app_id}, book)


if __name__ == "__main__":
    unittest.main()
