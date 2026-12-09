"""A malformed Main Agent decision is refused as invalid_agent_decision (a referee strike), never invalid_request."""

import unittest

from runtime.contract_checks import RuntimeFault
from runtime.contract_decision import Decision


class DecisionStrikeTests(unittest.TestCase):
    def test_unknown_or_missing_fields_are_a_strike_code(self):
        for bad in ({"action": "dispatch", "tool": "scan_zap", "extra": 1}, {"action": "dispatch"}):
            with self.assertRaises(RuntimeFault) as caught:
                Decision.parse(bad)
            self.assertEqual(caught.exception.code, "invalid_agent_decision")


if __name__ == "__main__":
    unittest.main()
